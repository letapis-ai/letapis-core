"""Codex mid-service break probe: what a codex session does when the
bridge it talks to is SIGKILLed while its call is in flight, and whether a new session on the
restarted address answers.

The engine double holds every `search` answer for a window, so the harness can kill the
bridge exactly while the codex tool call is pending. Codex is driven through a `-c` override
of `mcp_servers.*`, so no codex profile on the machine is touched. Everything this probe
starts is stopped in `finally`, whatever fails, and a taken preferred port yields to one the
OS picks — a stale listener must not pass the health check for the wrong bridge.

Run from the repository root:
    uv run --no-sync python benchmarks/codex_break_probe.py --port 13141

Observational: it prints what codex did, per phase; the exit code is 0 unless the harness
itself could not run.
"""
from __future__ import annotations

import argparse
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from tests.e2e.engine_double import (  # noqa: E402
    REGISTRY,
    SEARCH,
    TOOLS,
    EngineDouble,
    Reply,
    healthy,
    write_config,
)

HOLD_SECONDS = 15.0
PROMPT = (
    'Use the MCP server named "probe": call its search tool with the query "ping" exactly '
    "once, then report verbatim what came back and stop. Do not use any other tool."
)


def available_port(preferred: int) -> int:
    """The preferred port when it is free, else one the OS picks."""
    with socket.socket() as s:
        try:
            s.bind(("127.0.0.1", preferred))
            return preferred
        except OSError:
            s.bind(("127.0.0.1", 0))
            return s.getsockname()[1]


def start_bridge(tmp: Path, double_url: str, port: int, handles: list) -> subprocess.Popen:
    config = write_config(tmp, double_url)
    errlog = open(tmp / f"bridge{port}.stderr", "w")
    handles.append(errlog)
    return subprocess.Popen(
        [sys.executable, "-m", "letapis_mcp", "--config", str(config),
         "--transport", "http", "--port", str(port)],
        cwd=str(tmp), stderr=errlog, stdout=subprocess.DEVNULL,
    )


def health(port: int, timeout: float = 20.0) -> bool:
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


def stop(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=13141)
    args = parser.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix="codex-break-"))
    port = available_port(args.port)
    if port != args.port:
        print(f"# the preferred port {args.port} is taken; using {port}")

    # Every search answer is held during phase 1, so the kill lands while the call is
    # in flight; the hold is lifted before phase 2, which must show a clean success.
    holding = {"on": True}
    held = Reply.json(200, {"status": "success", "results": []}, delay_seconds=HOLD_SECONDS)

    def serving(request):
        if request.path == TOOLS:
            return Reply.json(200, {"tools": REGISTRY["tools"]})
        if request.path == SEARCH and holding["on"]:
            return held
        return healthy(request)

    double = EngineDouble(serving)
    double.start()
    bridge: subprocess.Popen | None = None
    codex: subprocess.Popen | None = None
    handles: list = []
    try:
        bridge = start_bridge(tmp, double.url, port, handles)
        print(f"# double {double.url}, bridge on 127.0.0.1:{port}, tmp {tmp}")
        assert health(port), "bridge never answered health"

        # Phase 1: codex calls search; the bridge dies while the answer is held.
        phase1_out = open(tmp / "phase1.out", "w")
        handles.append(phase1_out)
        codex = subprocess.Popen(
            [
                "codex", "exec",
                "--dangerously-bypass-approvals-and-sandbox",
                "-C", str(tmp),
                "-c", f'mcp_servers.probe.url="http://127.0.0.1:{port}/mcp"',
                PROMPT,
            ],
            stdout=phase1_out, stderr=subprocess.STDOUT, text=True,
        )
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline and SEARCH not in double.seen:
            time.sleep(0.3)
        if SEARCH in double.seen:
            time.sleep(0.5)
            os.kill(bridge.pid, signal.SIGKILL)
            bridge.wait(timeout=10)
            print("# bridge SIGKILLed while the search answer was held")
        else:
            print("# the engine never saw the search call — codex did not reach the tool")
        rc1 = codex.wait(timeout=180)
        print(f"# phase 1: codex exit {rc1}; tail:\n{(tmp / 'phase1.out').read_text()[-2500:]}")

        # Phase 2: the service is back on the same address; a new codex session must answer.
        holding["on"] = False
        stop(codex)
        codex = None
        bridge = start_bridge(tmp, double.url, port, handles)
        back = health(port)
        print(f"# restarted bridge healthy: {back}")
        if back:
            phase2_out = open(tmp / "phase2.out", "w")
            handles.append(phase2_out)
            codex = subprocess.Popen(
                [
                    "codex", "exec",
                    "--dangerously-bypass-approvals-and-sandbox",
                    "-C", str(tmp),
                    "-c", f'mcp_servers.probe.url="http://127.0.0.1:{port}/mcp"',
                    PROMPT,
                ],
                stdout=phase2_out, stderr=subprocess.STDOUT, text=True,
            )
            rc2 = codex.wait(timeout=180)
            print(f"# phase 2: codex exit {rc2}; tail:\n{(tmp / 'phase2.out').read_text()[-2500:]}")
    finally:
        stop(codex)
        stop(bridge)
        double.stop()
        for handle in handles:
            handle.close()


if __name__ == "__main__":
    main()