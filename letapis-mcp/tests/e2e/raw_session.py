"""A raw JSON-RPC stdio client that speaks the 2026-07-28 wire to the proxy process.

The SDK's own client sends 2025-typed requests, so probes that must be answered the way the
new revision answers them drive the process directly: write a line, read a line, exactly what
`claude -p` on v2.3.0 does (server/discover + per-request `params._meta`).

Reading runs in a thread the way the SDK client reads in a task: every line the proxy writes
is taken as soon as it arrives. A client that reads only while it waits for one answer loses
whatever the server writes after that answer — and a `tools/list_changed` notification is
written after the answer it belongs to, so a probe that expects it must not be the one
choosing when to read.
"""
from __future__ import annotations

import json
import subprocess
import sys
import threading
from pathlib import Path

CLIENT_INFO = {"name": "molly-raw", "title": "molly raw probe", "version": "0"}

SUBSCRIPTION_ID_META_KEY = "io.modelcontextprotocol/subscriptionId"
"""Reserved `_meta` key stamping every frame of a `subscriptions/listen` stream.

Spelled out (not imported from `mcp.shared.subscriptions`) to keep the probe a pure
wire client: the host's own SDK client is the only other reader of this key.
"""
ACK_METHOD = "notifications/subscriptions/acknowledged"
"""First frame of every listen stream: the server's acknowledgement of the filter."""


class RawSession:
    """One stdio session against the proxy configured by `config`, with a reusable transcript."""

    def __init__(self, config: Path, transcript: Path | None = None) -> None:
        # The proxy's own stderr goes next to the config, the way the SDK session keeps it:
        # a probe that has to explain a missing answer reads what the process said.
        self.stderr_path = config.parent / "proxy.stderr"
        with open(self.stderr_path, "w") as errlog:
            self._proc = subprocess.Popen(
                [sys.executable, "-m", "letapis_mcp", "--config", str(config)],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=errlog,
                text=True,
            )
        self._transcript = open(transcript, "w") if transcript else None
        self.notifications: list[dict] = []
        """Server-initiated messages (no `id`), read as they arrive.

        The SDK client hands these to its `message_handler`; a raw probe needs the same
        reach: the answer to a request and a notification can come in either order, and the
        notification is what several probes assert on.
        """
        self._answers: dict[str, dict] = {}
        self._seen = threading.Condition()
        self._reader = threading.Thread(target=self._read_all, daemon=True)
        self._reader.start()

    def _log(self, line: str) -> None:
        if self._transcript:
            self._transcript.write(line + "\n")
            self._transcript.flush()

    def _read_all(self) -> None:
        """Every line the process writes, in order: parked, then waited for by `request`."""
        for line in self._proc.stdout:
            if not line.strip():
                continue
            message = json.loads(line)
            with self._seen:
                self._log(f"S>C {json.dumps(message)}")
                if message.get("id") is None:
                    self.notifications.append(message)
                else:
                    self._answers[str(message["id"])] = message
                self._seen.notify_all()

    def meta(self, extensions: dict[str, dict] | None = None) -> dict:
        caps: dict = {"roots": {"listChanged": True}}
        if extensions is not None:
            caps["extensions"] = extensions
        return {
            "io.modelcontextprotocol/protocolVersion": "2026-07-28",
            "io.modelcontextprotocol/clientInfo": CLIENT_INFO,
            "io.modelcontextprotocol/clientCapabilities": caps,
        }

    def request(self, method: str, params: dict, timeout: float = 5.0) -> dict:
        """Send one request line, return the parsed response object (`result` or `error`)."""
        self._next_id = getattr(self, "_next_id", 0) + 1
        request_id = self._next_id
        raw = json.dumps({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})
        with self._seen:
            self._log(f"C>S {raw}")
            self._proc.stdin.write(raw + "\n")
            self._proc.stdin.flush()
            deadline = timeout
            while str(request_id) not in self._answers:
                if not self._seen.wait(deadline):
                    raise TimeoutError(f"{method}: no answer within {timeout}s")
                deadline = None
            return self._answers.pop(str(request_id))

    def discover(self, extensions: dict[str, dict] | None = None) -> dict:
        return self.request(
            "server/discover", {"_meta": self.meta(extensions)}
        )["result"]

    def call_tool(self, name: str, arguments: dict, extensions: dict[str, dict] | None = None) -> dict:
        params = {"name": name, "arguments": arguments, "_meta": self.meta(extensions)}
        return self.request("tools/call", params)["result"]

    def list_tools(self, extensions: dict[str, dict] | None = None) -> dict:
        """`tools/list`: what the server shows this client — and the moment it records as shown.

        The proxy remembers, per connected head (`server._hosts`, keyed by session), the surface
        that head was shown, and only ever announces a difference from it — so a probe that
        expects a notification has to be listed once first, exactly as every real host does
        after `initialize`.
        """
        return self.request("tools/list", {"_meta": self.meta(extensions)})["result"]

    def subscribe(self, extensions: dict[str, dict] | None = None, timeout: float = 5.0) -> dict:
        """Open a `subscriptions/listen` stream the way a v2 host opens one; return its ack frame.

        At this wire the response to the request IS the stream: the server answers with an
        `notifications/subscriptions/acknowledged` notification (the first frame, carrying
        the request id under `params._meta`), then delivers every event kind the request
        asked for — a `notifications/tools/list_changed` rides the same stream, not the
        answer channel. So this cannot go through `request()`: a JSON-RPC response to the
        id only arrives when the stream ends. The host's client mints string ids
        (`listen-N`) so stream frames can never be confused with answers to numbered
        requests — the same rule is followed here. A server that does not serve the method
        answers the request with an error: that is raised, it reads as «no subscription».
        """
        self._next_listen = getattr(self, "_next_listen", 0) + 1
        sub_id = f"listen-{self._next_listen}"
        params = {"notifications": {"toolsListChanged": True}, "_meta": self.meta(extensions)}
        raw = json.dumps({"jsonrpc": "2.0", "id": sub_id, "method": "subscriptions/listen", "params": params})
        with self._seen:
            self._log(f"C>S {raw}")
            self._proc.stdin.write(raw + "\n")
            self._proc.stdin.flush()
            deadline = timeout
            while True:
                ack = next(
                    (
                        n
                        for n in self.notifications
                        if n.get("method") == ACK_METHOD
                        and n.get("params", {}).get("_meta", {}).get(SUBSCRIPTION_ID_META_KEY) == sub_id
                    ),
                    None,
                )
                if ack is not None:
                    return ack
                if sub_id in self._answers:
                    raise RuntimeError(f"server refused subscriptions/listen: {json.dumps(self._answers[sub_id])}")
                if not self._seen.wait(deadline):
                    raise TimeoutError(f"subscriptions/listen: no ack within {timeout}s")
                deadline = None

    def close(self) -> None:
        self._proc.stdin.close()
        try:
            self._proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self._proc.terminate()
            self._proc.wait(timeout=5)
        self._reader.join(timeout=2)
        self._proc.stdout.close()
        if self._transcript:
            self._transcript.close()
