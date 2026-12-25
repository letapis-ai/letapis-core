"""A refused notification costs nobody an answer, and the head that refused it hears it later.

The announcement rides at the end of every answer; a notification that fails is plumbing, and
plumbing must not replace the answer the caller paid for. The bridge is the real one. One head
is a session object handed to the listing handler, whose writes refuse; the other is a real
client over HTTP, and it is still told.
"""
from __future__ import annotations

import asyncio
import threading
from types import SimpleNamespace

import pytest
from mcp import ClientSession, types
from mcp.client.streamable_http import streamable_http_client

import letapis_mcp.server as srv
from tests.e2e.engine_double import (
    REGISTRY,
    SEARCH_ANSWER,
    TOOLS,
    EngineDouble,
    Reply,
    healthy,
    write_config,
)
from tests.e2e.running_bridge import running_bridge
from tests.heads import Head

pytestmark = pytest.mark.asyncio


async def test_a_refused_write_in_one_head_does_not_replace_the_callers_answer(tmp_path):
    # The engine lists one name short at first; calling that name makes the bridge load the
    # full list, which is news to both heads.
    state = {"tools": [t for t in REGISTRY["tools"] if t["name"] != "search"]}

    def serving(request):
        if request.path == TOOLS:
            return Reply.json(200, {"tools": state["tools"]})
        return healthy(request)

    double = EngineDouble(serving)
    double.start()
    refusing = Head("refusing", failures=1)
    told = asyncio.Event()

    async def hear(message) -> None:
        if isinstance(getattr(message, "root", message), types.ToolListChangedNotification):
            told.set()

    ctx = SimpleNamespace(session=refusing, meta=None, protocol_version="2025-11-25")
    try:
        with running_bridge(write_config(tmp_path, double.url)) as bridge:
            async with streamable_http_client(f"{bridge.url}/mcp") as (read, write):
                async with ClientSession(read, write, message_handler=hear) as session:
                    await session.initialize()
                    await session.list_tools()
                    await asyncio.to_thread(bridge.run, srv.list_tools(ctx, None))
                    state["tools"] = REGISTRY["tools"]

                    answer = await asyncio.to_thread(bridge.run, srv.answer_call(
                        srv.get_engines().default, "search", {"query": "x"}
                    ))

                    await asyncio.wait_for(told.wait(), 10)
    finally:
        double.stop()

    assert answer == SEARCH_ANSWER, answer
    assert (refusing.failures, refusing.notified) == (0, 0), "the write was never refused"


async def test_a_head_that_refused_the_news_waits_for_somebodys_call(tmp_path, monkeypatch):
    down = True
    told = threading.Event()

    class RefusingOnce(Head):
        async def send_tool_list_changed(self) -> None:
            await super().send_tool_list_changed()
            told.set()

    def warming(request):
        return Reply.json(503, {"detail": "warming up"}) if down and request.path == TOOLS else healthy(request)

    double, head = EngineDouble(warming), RefusingOnce("refusing", failures=1)
    double.start()
    monkeypatch.setenv("LETAPIS_ENGINE_POLL_SECONDS", "0.05")
    ctx = SimpleNamespace(session=head, meta=None, protocol_version="2025-11-25")
    try:
        with running_bridge(write_config(tmp_path, double.url)) as bridge:
            shown = await asyncio.to_thread(bridge.run, srv.list_tools(ctx, None))
            down = False
            heard = await asyncio.to_thread(told.wait, 5)
    finally:
        double.stop()

    assert [t.name for t in shown.tools] == ["letapis_status", "fetch_file"]
    assert heard and (head.failures, head.notified) == (0, 1), (head.failures, head.notified)
