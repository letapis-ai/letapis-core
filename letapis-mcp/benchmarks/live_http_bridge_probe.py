"""Manual live-run harness for the HTTP bridge.

Starts the engine double and the real proxy on `--transport http`, then plays four things
the automated probes do not cover: the initialize answer a handshake-era client gets off
the raw wire, the engine's instructions reaching an HTTP client, a head that died without
saying goodbye while another keeps working, and a restart mid-service.

Run from the repository root:
    uv run --no-sync python benchmarks/live_http_bridge_probe.py --port 13131

Prints one line per check; the exit code is the number of failed checks.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import signal
import subprocess
import sys
import time
import urllib.request
from copy import deepcopy
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from mcp import ClientSession  # noqa: E402
from mcp.client.streamable_http import streamable_http_client  # noqa: E402

from tests.e2e.engine_double import (  # noqa: E402
    REGISTRY,
    SEARCH,
    TOOLS,
    EngineDouble,
    Reply,
    healthy,
    write_config,
)

INSTRUCTIONS = "live-run: the engine's own account of itself"

failures = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global failures
    if not ok:
        failures += 1
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


def head_subprocess(port: int) -> None:
    """Role: one head that connects, lists, says READY and waits to be killed."""

    async def run():
        async with streamable_http_client(f"http://127.0.0.1:{port}/mcp") as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                await session.list_tools()
                print("READY", flush=True)
                await asyncio.sleep(120)

    asyncio.run(run())


async def orchestrator(port: int, tmp: Path) -> None:
    state = {"engine": {"tools": REGISTRY["tools"], "instructions": INSTRUCTIONS}}
    unavailable = Reply.json(503, {"detail": "warming up"})

    def serving(request):
        if request.path == TOOLS:
            return Reply.json(200, state["engine"])
        if request.path == SEARCH and state.get("call"):
            return state["call"]
        return healthy(request)

    double = EngineDouble(serving)
    double.start()
    config = write_config(tmp, double.url)
    errlog = open(tmp / "bridge.stderr", "w")
    bridge = subprocess.Popen(
        [sys.executable, "-m", "letapis_mcp", "--config", str(config),
         "--transport", "http", "--port", str(port)],
        cwd=str(tmp), stderr=errlog, stdout=subprocess.DEVNULL,
    )

    def health(timeout: float = 30.0) -> bool:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1) as r:
                    if r.status == 200:
                        return True
            except OSError:
                pass
            time.sleep(0.2)
        return False

    try:
        check("health answers a plain GET", health(), f"port {port}")

        # A handshake-era client's initialize, off the raw wire: the capabilities answer
        # must be the one the stdio branch advertises, list changes deliverable.
        body = json.dumps({
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                       "clientInfo": {"name": "raw-handshake", "version": "0"}},
        }).encode()
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/mcp", data=body,
            headers={"Content-Type": "application/json",
                     "Accept": "application/json, text/event-stream"},
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                raw = r.read().decode()
            payload = None
            for line in raw.splitlines():
                if line.startswith("data:"):
                    payload = json.loads(line[5:].strip())
            if payload is None:
                payload = json.loads(raw)
            result = payload.get("result", {})
            tools_cap = (result.get("capabilities") or {}).get("tools") or {}
            check(
                "handshake-era initialize advertises tools.listChanged",
                tools_cap.get("listChanged") is True,
                f"protocolVersion={result.get('protocolVersion')!r} capabilities.tools={tools_cap}",
            )
        except Exception as e:
            check("handshake-era initialize advertises tools.listChanged", False, f"wire error: {e}")

        # Two SDK heads: the engine's instructions must reach the client, and after one
        # head dies without a goodbye the other must still work and still be told.
        class Head:
            def __init__(self):
                self.list_changed = 0

            async def __call__(self, message):
                from mcp import types

                if isinstance(getattr(message, "root", message), types.ToolListChangedNotification):
                    self.list_changed += 1

        head_a = subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "--head-subprocess", "--port", str(port)],
            stdout=subprocess.PIPE, text=True, stderr=subprocess.DEVNULL,
        )
        ready = head_a.stdout.readline().strip()  # noqa: F841
        check("head A connected and listed", ready == "READY", ready)

        b = Head()
        async with streamable_http_client(f"http://127.0.0.1:{port}/mcp") as (read, write):
            async with ClientSession(read, write, message_handler=b) as session_b:
                answer = await session_b.initialize()
                check(
                    "the engine's instructions reach the HTTP client",
                    answer.instructions == INSTRUCTIONS,
                    repr(answer.instructions),
                )
                shown_b = {t.name for t in (await session_b.list_tools()).tools}
                check("head B listed the full set", {"search", "fetch_file"} <= shown_b, str(sorted(shown_b)))

                # A dies mid-service without DELETE; the bridge must not carry its ghost.
                os.kill(head_a.pid, signal.SIGKILL)
                head_a.wait(timeout=10)
                await asyncio.sleep(2.0)

                # The change that forces a reload, the stdio probes' own recipe: one call
                # the engine refuses (the kept list is forgotten), then a changed schema
                # and a call that must answer in full — and tell the head.
                state["call"] = unavailable
                await session_b.call_tool("search", {"query": "x"})
                state["call"] = None
                changed = deepcopy(REGISTRY)
                changed["tools"][0]["inputSchema"]["properties"]["limit"] = {"type": "integer"}
                state["engine"] = {"tools": changed["tools"], "instructions": INSTRUCTIONS}

                try:
                    result = await session_b.call_tool("search", {"query": "x"})
                    payload = json.loads(result.content[0].text)
                    ok = payload.get("status") == "success"
                    detail = str(payload)[:200]
                except Exception as e:
                    ok, detail = False, f"{type(e).__name__}: {e}"
                await session_b.send_ping()
                check(
                    "the living head's call still answers after the other head died",
                    ok,
                    detail,
                )
                check(
                    "the living head was told about the change",
                    b.list_changed == 1 and ok,
                    f"list_changed={b.list_changed}",
                )
                if not ok:
                    tail = (tmp / "bridge.stderr").read_text()[-1500:]
                    print("# bridge.stderr tail:\n" + tail)

        # Restart mid-service: the address comes back and a new head gets the full set.
        state["engine"] = {"tools": REGISTRY["tools"], "instructions": INSTRUCTIONS}
        bridge.terminate()
        bridge.wait(timeout=10)
        check("the stopped bridge stops answering health", not health(timeout=3))
        errlog2 = open(tmp / "bridge.stderr2", "w")
        bridge = subprocess.Popen(
            [sys.executable, "-m", "letapis_mcp", "--config", str(config),
             "--transport", "http", "--port", str(port)],
            cwd=str(tmp), stderr=errlog2, stdout=subprocess.DEVNULL,
        )
        check("the restarted bridge answers health", health())
        async with streamable_http_client(f"http://127.0.0.1:{port}/mcp") as (read, write):
            async with ClientSession(read, write) as session_c:
                await session_c.initialize()
                shown_c = {t.name for t in (await session_c.list_tools()).tools}
        check("a head after the restart gets the full set", {"search", "fetch_file"} <= shown_c, str(sorted(shown_c)))
    finally:
        if bridge.poll() is None:
            bridge.terminate()
            bridge.wait(timeout=10)
        double.stop()
        errlog.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=13131)
    parser.add_argument("--head-subprocess", action="store_true")
    parser.add_argument("--tmp", type=Path, default=None)
    args = parser.parse_args()

    if args.head_subprocess:
        head_subprocess(args.port)
        return

    import tempfile

    tmp = args.tmp or Path(tempfile.mkdtemp(prefix="live-http-bridge-"))
    tmp.mkdir(parents=True, exist_ok=True)
    print(f"# live run: port {args.port}, tmp {tmp}")
    asyncio.run(orchestrator(args.port, tmp))
    print(f"# {failures} failed check(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()