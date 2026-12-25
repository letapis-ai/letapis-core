"""What a client does when its session expired while it was idle.

The transport drops a session with no request in flight and no open GET stream
(`streamable_http_manager.py:72-76`); a head returning after the drop meets 404 "Session
not found". This probe measures three kinds of client against a bridge whose session
patience is a small number of seconds: a raw POST-only wire client (no GET stream by
construction), codex, and Claude Code. The server's own log is the witness: rejections,
idle timeouts and new transports are counted per phase, so the verdict does not rest on
the clients' prose.

The outcome feeds the service-shape decision: clients that heal on 404 keep the default
patience; clients that do not mean the service must lift or remove it
(`session_idle_timeout=None`).

Run from the repository root:
    uv run --no-sync python benchmarks/session_expiry_probe.py [--timeout 1.5]

Everything started here is stopped in `finally`; the exit code is 0 unless the harness
itself could not run.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import letapis_mcp.server as srv  # noqa: E402
from tests.e2e.engine_double import EngineDouble, healthy, write_config  # noqa: E402

PROMPT = (
    'Use the MCP server named "probe": call its search tool with the query "ping" exactly '
    "once, then report verbatim what came back and stop. Do not use any other tool."
)

MGR_LOGGER = "mcp.server.streamable_http_manager"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Witness(logging.Handler):
    """The manager's own account: rejections, idle timeouts, transports created."""

    def __init__(self) -> None:
        super().__init__()
        self.records: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record.getMessage())

    def since(self, mark: int, needle: str) -> int:
        return sum(needle in m for m in self.records[mark:])


class Bridge:
    """The product's app served in-process, in a loop of its own, with a short patience."""

    def __init__(self, port: int, patience: float) -> None:
        import uvicorn

        self.port = port
        self.app = srv.server.streamable_http_app(
            host="127.0.0.1", streamable_http_path="/mcp", session_idle_timeout=patience
        )
        self.server = uvicorn.Server(
            uvicorn.Config(self.app, host="127.0.0.1", port=port, log_level="warning")
        )
        self.loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self.loop = asyncio.new_event_loop()

        def run() -> None:
            asyncio.set_event_loop(self.loop)
            self.loop.run_until_complete(self.server.serve())

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            try:
                with socket.create_connection(("127.0.0.1", self.port), timeout=1):
                    return
            except OSError:
                time.sleep(0.2)
        raise RuntimeError("the bridge never opened its port")

    def run_on_loop(self, coro):
        assert self.loop is not None
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout=30)

    def stop(self) -> None:
        self.server.should_exit = True
        if self._thread is not None:
            self._thread.join(timeout=10)


def raw_request(port: int, payload: dict, session_id: str | None = None):
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if session_id:
        headers["mcp-session-id"] = session_id
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/mcp", data=json.dumps(payload).encode(), headers=headers
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, dict(r.headers), r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode()


def initialize_payload() -> dict:
    return {
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                   "clientInfo": {"name": "expiry-probe", "version": "0"}},
    }


def phase_raw(w: Witness, port: int, patience: float) -> None:
    mark = len(w.records)
    status, headers, body = raw_request(port, initialize_payload())
    session_id = headers.get("mcp-session-id")
    print(f"# raw: initialize -> {status}, session {session_id}")
    time.sleep(patience + 1.5)
    status, _, body = raw_request(
        port,
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        session_id,
    )
    print(f"# raw: tools/list after {patience + 1.5:.1f}s idle -> {status}: {body[:200]}")
    print(f"# raw: rejections={w.since(mark, 'Rejected request')} "
          f"idle-timeouts={w.since(mark, 'idle timeout')} "
          f"transports={w.since(mark, 'Created new transport')}")


def run_cli(cmd: list[str], out_path: Path, timeout: float) -> int:
    with open(out_path, "w") as out:
        proc = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, text=True)
        try:
            return proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            return -1


def phase_sdk(w: Witness, port: int, patience: float) -> None:
    """The mcp-SDK client — the shape most scripts take. The witnesses tell the two ways it
    can survive: a second transport means it re-initialized itself (healed); one transport
    and an answer mean it held the session with an open stream all along."""

    async def run() -> None:
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client

        mark = len(w.records)
        async with streamable_http_client(f"http://127.0.0.1:{port}/mcp") as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                await asyncio.sleep(patience + 1.5)
                try:
                    tools = await session.list_tools()
                    outcome = f"answered ({len(tools.tools)} tools)"
                except Exception as e:
                    outcome = f"raised {type(e).__name__}: {e}"
                    try:
                        tools = await session.list_tools()
                        outcome += f"; retry answered ({len(tools.tools)} tools)"
                    except Exception as e2:
                        outcome += f"; retry raised {type(e2).__name__}: {e2}"
                print(f"# sdk client: {outcome}")
                print(f"# sdk: rejections={w.since(mark, 'Rejected request')} "
                      f"idle-timeouts={w.since(mark, 'idle timeout')} "
                      f"transports={w.since(mark, 'Created new transport')}")

    asyncio.run(run())


def phase_codex(w: Witness, port: int, tmp: Path) -> None:
    if shutil.which("codex") is None:
        print("# codex: not installed on this machine — not run")
        return
    mark = len(w.records)
    rc = run_cli(
        [
            "codex", "exec", "--dangerously-bypass-approvals-and-sandbox",
            "-C", str(tmp),
            "-c", f'mcp_servers.probe.url="http://127.0.0.1:{port}/mcp"',
            PROMPT,
        ],
        tmp / "codex.out", timeout=240,
    )
    tail = (tmp / "codex.out").read_text()[-1800:]
    print(f"# codex: exit {rc}; rejections={w.since(mark, 'Rejected request')} "
          f"idle-timeouts={w.since(mark, 'idle timeout')} "
          f"transports={w.since(mark, 'Created new transport')}")
    print(f"# codex tail:\n{tail}")


def phase_claude(w: Witness, port: int, tmp: Path) -> None:
    if shutil.which("claude") is None:
        print("# claude: not installed on this machine — not run")
        return
    project = tmp / "cc-project"
    project.mkdir(exist_ok=True)
    (project / ".mcp.json").write_text(json.dumps(
        {"mcpServers": {"probe": {"type": "http", "url": f"http://127.0.0.1:{port}/mcp"}}}
    ))
    mark = len(w.records)
    rc = run_cli(["claude", "-p", "--dangerously-skip-permissions", PROMPT],
                 tmp / "claude.out", timeout=240)
    tail = (tmp / "claude.out").read_text()[-1800:]
    print(f"# claude: exit {rc}; rejections={w.since(mark, 'Rejected request')} "
          f"idle-timeouts={w.since(mark, 'idle timeout')} "
          f"transports={w.since(mark, 'Created new transport')}")
    print(f"# claude tail:\n{tail}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--timeout", type=float, default=1.5, help="session idle patience, seconds")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--with-cli", action="store_true",
                        help="also run the codex and Claude Code phases (model calls, minutes)")
    args = parser.parse_args()

    witness = Witness()
    logger = logging.getLogger(MGR_LOGGER)
    logger.addHandler(witness)
    logger.setLevel(logging.INFO)

    tmp = Path(tempfile.mkdtemp(prefix="session-expiry-"))
    double = EngineDouble(healthy)
    double.start()
    config_path = write_config(tmp, double.url)
    port = args.port or free_port()
    bridge = Bridge(port, args.timeout)
    try:
        bridge.start()
        # The in-process app serves the proxy's real handlers, opened from the settings file.
        bridge.run_on_loop(srv._open_services(str(config_path)))
        print(f"# bridge on 127.0.0.1:{port}, session patience {args.timeout}s, double {double.url}")
        print("## phase A — raw POST-only client (no GET stream by construction)")
        phase_raw(witness, port, args.timeout)
        print("## phase A2 — mcp-SDK client")
        phase_sdk(witness, port, args.timeout)
        if args.with_cli:
            print("## phase B — codex")
            phase_codex(witness, port, tmp)
            print("## phase C — Claude Code")
            phase_claude(witness, port, tmp)
    finally:
        bridge.stop()
        double.stop()
        logger.removeHandler(witness)


if __name__ == "__main__":
    main()