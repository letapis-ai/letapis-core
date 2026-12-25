"""A bridge told to stop answers the call it has started and then exits, although the head
that made it is still connected.

The proxy is a real process on `--transport http`; the engine is the loopback double.
"""
from __future__ import annotations

import asyncio
import contextlib
import signal
import socket
import subprocess
import threading
import time

import pytest

from tests.e2e.engine_double import (
    SEARCH,
    SEARCH_ANSWER,
    EngineDouble,
    Reply,
    call,
    healthy,
    write_config,
)
from tests.e2e.test_the_http_bridge_serves_many_heads import Bridge, Head, head

pytestmark = pytest.mark.asyncio


def listening(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


async def test_a_stopped_bridge_exits_while_a_head_is_still_connected(tmp_path):
    release = threading.Event()

    def held_search(request):
        if request.path == SEARCH:
            release.wait(30)
            return Reply.json(200, SEARCH_ANSWER)
        return healthy(request)

    double = EngineDouble(held_search)
    bridge = None
    answer = exit_code = None
    try:
        double.start()
        bridge = Bridge(write_config(tmp_path, double.url, timeout=30))
        bridge.start()
        assert bridge.health(), "the bridge never answered GET /health"
        # The client of a bridge that went away may complain on the way out; what it saw
        # is collected first and judged below.
        with contextlib.suppress(Exception):
            async with head(bridge.url, Head()) as session:
                await session.list_tools()
                in_flight = asyncio.create_task(call(session, "search", {"query": "x"}))
                deadline = time.monotonic() + 5
                while SEARCH not in double.seen and time.monotonic() < deadline:
                    await asyncio.sleep(0.05)
                bridge._proc.send_signal(signal.SIGTERM)
                while listening(bridge.port) and time.monotonic() < deadline:
                    await asyncio.sleep(0.05)
                # A bridge that drops its streams on stop does so within 0.5 s of closing
                # the port: give it that chance before the engine is allowed to answer.
                await asyncio.wait({in_flight}, timeout=2)
                release.set()
                answer = await asyncio.wait_for(in_flight, timeout=10)
                with contextlib.suppress(subprocess.TimeoutExpired):
                    exit_code = await asyncio.to_thread(bridge._proc.wait, 15)
    finally:
        release.set()
        if bridge and bridge._proc and bridge._proc.poll() is None:
            bridge.kill()
        double.stop()

    assert SEARCH in double.seen, "the call never reached the engine: nothing was in flight"
    assert answer == SEARCH_ANSWER, answer
    assert exit_code is not None, "15 s after SIGTERM the bridge was still running"
