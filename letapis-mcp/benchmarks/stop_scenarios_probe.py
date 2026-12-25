"""What a bridge does on SIGTERM, per way a client holds it.

Starts its own bridge and engine double for each scenario. Run from the repository root:
    uv run --no-sync python benchmarks/stop_scenarios_probe.py

Prints one line per scenario: exit code (None = still running after 20 s) and the seconds
taken. The harness stops whatever it started.
"""
import asyncio, contextlib, json, signal, socket, subprocess, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests.e2e.engine_double import SEARCH, SEARCH_ANSWER, EngineDouble, Reply, healthy, write_config
from tests.e2e.test_the_http_bridge_serves_many_heads import Bridge


def slow(request):
    return Reply.json(200, SEARCH_ANSWER, delay_seconds=3) if request.path == SEARCH else healthy(request)


def rpc(sock, port, body, session=None, method="POST"):
    data = json.dumps(body).encode() if body is not None else b""
    lines = [f"{method} /mcp HTTP/1.1", f"Host: 127.0.0.1:{port}",
             "Accept: application/json, text/event-stream",
             "Content-Type: application/json", f"Content-Length: {len(data)}"]
    if session:
        lines += [f"Mcp-Session-Id: {session}", "Mcp-Protocol-Version: 2025-06-18"]
    sock.sendall(("\r\n".join(lines) + "\r\n\r\n").encode() + data)


def open_session(port):
    with socket.create_connection(("127.0.0.1", port), timeout=10) as s:
        rpc(s, port, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "raw", "version": "0"}}})
        got = b""
        while b'"result"' not in got:
            chunk = s.recv(65536)
            if not chunk:
                raise RuntimeError(f"initialize: the bridge closed the connection, got {got!r}")
            got += chunk
    session = [l for l in got.decode().split("\r\n") if l.lower().startswith("mcp-session-id")]
    return session[0].split(": ")[1]


async def scenario(name):
    tmp = Path(tempfile.mkdtemp(prefix="stop-scenarios-")).resolve()
    double = EngineDouble(slow)
    bridge = None
    held = []
    try:
        double.start()
        bridge = Bridge(write_config(tmp, double.url, timeout=10))
        bridge.start()
        assert bridge.health()
        s = None
        if name != "no-client":
            sid = open_session(bridge.port)
            s = socket.create_connection(("127.0.0.1", bridge.port), timeout=10)
            held.append(s)
            if name == "idle-keepalive":
                s.sendall(b"GET /health HTTP/1.1\r\nHost: x\r\n\r\n")
                s.recv(65536)
            elif name == "get-stream":
                rpc(s, bridge.port, None, sid, "GET")
            elif name == "half-request":
                s.sendall(b"POST /mcp HTTP/1.1\r\nHost: x\r\nContent-Length: 100\r\n\r\n{")
            else:
                rpc(s, bridge.port, {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                                     "params": {"name": "search", "arguments": {"query": "x"}}}, sid)
            await asyncio.sleep(1)
        t0 = time.monotonic()
        bridge._proc.send_signal(signal.SIGTERM)
        with contextlib.suppress(subprocess.TimeoutExpired):
            await asyncio.to_thread(bridge._proc.wait, 20)
        code = bridge._proc.poll()
        extra = ""
        if name == "call-in-flight":
            got = b""
            with contextlib.suppress(OSError):
                while chunk := s.recv(65536):
                    got += chunk
            extra = f" answered={b'status' in got}"
        print(f"{name:16} exit={code} after={time.monotonic() - t0:.1f}s{extra}")
        log = (tmp / "bridge.stderr").read_text().splitlines()
        print("    ", [l for l in log if l.startswith(("INFO:     Wait", "ERROR"))][:3])
    finally:
        for h in held:
            h.close()
        if bridge and bridge._proc and bridge._proc.poll() is None:
            bridge._proc.kill()
            bridge._proc.wait()
        double.stop()


async def main():
    for name in ("no-client", "idle-keepalive", "get-stream", "call-in-flight", "half-request"):
        await scenario(name)


if __name__ == "__main__":
    asyncio.run(main())
