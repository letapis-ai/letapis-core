"""What a head sees when one of several engines hangs, dies or comes back with other tools.

The engines are loopback doubles; a hung one holds `GET /api/v1/tools` far longer than a probe
waits, so an answer that depends on it does not arrive in time.
"""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from mcp import types

from tests.e2e.engine_double import (
    HANG,
    REGISTRY,
    SEARCH,
    TOOLS,
    EngineDouble,
    Reply,
    call,
    healthy,
    listed,
    proxy,
    unused_url,
    write_engines_config,
)

pytestmark = pytest.mark.asyncio

WITH_EXTRA = {"tools": [*REGISTRY["tools"], {
    "name": "extra", "endpoint": "/extra", "inputSchema": {"type": "object", "properties": {}}}]}


class Changing(EngineDouble):
    """An engine whose answers are set by the probe while it runs."""

    def __init__(self, tools: object, search: object = None) -> None:
        self.tools, self.search = tools, search
        super().__init__(self._answer)

    def _answer(self, request):
        if request.path == TOOLS:
            return self.tools
        if request.path == SEARCH and self.search is not None:
            return self.search
        return healthy(request)


class Host:
    """Hears `tools/list_changed`."""

    def __init__(self) -> None:
        self.told = asyncio.Event()

    async def __call__(self, message) -> None:
        if isinstance(getattr(message, "root", message), types.ToolListChangedNotification):
            self.told.set()


@pytest.fixture
def running():
    started = []

    def start(engine: EngineDouble) -> EngineDouble:
        engine.start()
        started.append(engine)
        return engine

    yield start
    for engine in started:
        engine.stop()


def over(
    home: Path, host: Host | None = None, poll: float = 0.05, patience: float | None = None,
    **engines: EngineDouble,
):
    config = write_engines_config(
        home, {n: e.url for n, e in engines.items()}, "local", timeout=30, patience=patience
    )
    env = {"LETAPIS_SERVER_URL": unused_url(), "LETAPIS_ENGINE_POLL_SECONDS": str(poll)}
    return proxy(config, host, env)


SERVED = Reply.json(200, REGISTRY)


async def test_a_hung_default_engine_holds_the_start_and_the_tool_list(tmp_path, running):
    local, other = running(Changing(HANG)), running(Changing(SERVED))
    async with asyncio.timeout(15):
        async with over(tmp_path, patience=0.3, local=local, **{"global": other}) as session:
            names = await listed(session)
            answer = await call(session, "search", {"query": "x", "engine": "global"})
    assert "search" in names and "letapis_status" not in names
    assert (answer["engine"], answer["status"]) == ("global", "success")


async def test_an_engine_back_with_new_tools_waits_for_somebodys_call(tmp_path, running):
    local, other, host = running(Changing(SERVED)), running(Changing(SERVED)), Host()
    async with over(tmp_path, host, local=local, **{"global": other}) as session:
        other.tools = other.search = Reply.json(503, {"detail": "restarting"})
        lost = await call(session, "search", {"query": "x", "engine": "global"})
        other.tools, other.search = Reply.json(200, WITH_EXTRA), None
        async with asyncio.timeout(5):
            await host.told.wait()
        names = await listed(session)
    assert lost["status"] == "unavailable"
    assert "extra" in names


async def test_a_hung_engine_holds_the_news_of_another(tmp_path, running):
    local, hung = running(Changing(SERVED)), running(Changing(HANG))
    other, host = running(Changing(Reply.json(503, {"detail": "warming up"}))), Host()
    async with over(tmp_path, host, patience=0.3, local=local, hung=hung, **{"global": other}) as session:
        other.tools = Reply.json(200, WITH_EXTRA)
        async with asyncio.timeout(5):
            await host.told.wait()
        names = await listed(session)
    assert "extra" in names


async def test_a_list_that_came_after_the_answer_stays_untold(tmp_path, running):
    # The list lands between two rounds of the watch, so no round finds the engine silent.
    local, host = running(Changing(SERVED)), Host()
    slow = running(Changing(Reply.json(200, WITH_EXTRA, delay_seconds=0.5)))
    async with over(tmp_path, host, poll=1.5, patience=0.2, local=local, **{"global": slow}) as session:
        async with asyncio.timeout(8):
            await host.told.wait()
        names = await listed(session)
    assert "extra" in names


BROKEN = Reply(200, b"\xff\xfe\x00")
"""An answer the proxy cannot decode: the error is not one of those it has words for."""


async def test_a_failure_before_the_call_is_thrown_past_the_answer(tmp_path, running):
    local, other = running(Changing(SERVED)), running(Changing(SERVED))
    async with over(tmp_path, local=local, **{"global": other}) as session:
        local.tools = BROKEN
        answer = await call(session, "search", {"query": "x", "depth": 2})
    assert (answer["engine"], answer["status"]) == ("local", "engine_error")
    assert "search" in answer["message"]


async def test_a_list_that_cannot_be_refreshed_replaces_the_answer(tmp_path, running):
    local, other = running(Changing(SERVED)), running(Changing(SERVED))
    config = write_engines_config(tmp_path, {"local": local.url, "global": other.url}, "local")
    config.write_text(config.read_text().replace("timeout: 0.5}", "timeout: 0.5, tools_ttl_seconds: 0.0001}"))
    async with proxy(config, env={"LETAPIS_SERVER_URL": unused_url()}) as session:
        local.tools = BROKEN
        answer = await call(session, "search", {"query": "x"})
    assert answer["status"] == "success"
