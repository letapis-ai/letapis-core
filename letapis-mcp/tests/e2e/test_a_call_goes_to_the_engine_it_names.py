"""One proxy over two engines: a call goes to the engine it names, and the answer says which it was.

Both engines are loopback doubles, and each answers a search with a path of its own, so an
answer from the wrong engine is visible. The environment names an address nobody listens on:
a proxy that does not read the engine list would ask there and not at the machine's own engine.
"""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from mcp import types

from tests.e2e.engine_double import (
    HANG,
    SEARCH_ANSWER,
    TOOLS,
    EngineDouble,
    Reply,
    call,
    engines,  # noqa: F401 — the fixture
    healthy,
    listed,
    over,
    proxy,
    unused_url,
    write_config,
    write_engines_config,
)

pytestmark = pytest.mark.asyncio


async def test_a_call_that_names_no_engine_leaves_the_default_one(tmp_path, engines):
    local, other = engines
    async with over(tmp_path, local, other) as session:
        answer = await call(session, "search", {"query": "x"})
    assert answer["engine"] == "local"
    assert [(r["engine"], r["path"]) for r in answer["results"]] == [
        ("local", "/local/a.md"), ("local", "/local/b.md")]
    assert other.searches == []


async def test_a_named_engine_is_not_the_one_asked(tmp_path, engines):
    local, other = engines
    async with over(tmp_path, local, other) as session:
        answer = await call(session, "search", {"query": "x", "engine": "global", "depth": 2})
    assert answer["engine"] == "global"
    assert [r["engine"] for r in answer["results"]] == ["global", "global"]
    assert other.searches == [{"query": "x", "depth": 2}]
    assert local.searches == []


async def test_an_unknown_engine_is_answered_by_another_one(tmp_path, engines):
    local, other = engines
    async with over(tmp_path, local, other) as session:
        answer = await call(session, "search", {"query": "x", "engine": "nas"})
    assert answer["status"] == "unknown_engine"
    assert all(word in answer["message"] for word in ("nas", "local", "global"))
    assert local.searches == other.searches == []


async def test_a_parameter_the_engine_does_not_know_is_dropped_in_silence(tmp_path, engines):
    local, other = engines
    async with over(tmp_path, local, other) as session:
        answer = await call(session, "search", {"query": "x", "depth": 2})
    assert answer["status"] == "unknown_parameter"
    assert answer["engine"] == "local"
    assert all(word in answer["message"] for word in ("depth", "local", "global"))
    assert local.searches == []


async def test_a_file_is_fetched_from_another_engine_than_named(tmp_path, engines):
    async with over(tmp_path, *engines) as session:
        answer = await call(session, "fetch_file", {"path": "/w/a.md", "engine": "global"})
    assert answer["engine"] == "global"
    assert Path(answer["local_path"]).read_text() == "body of global"


async def test_a_silent_second_engine_holds_the_tool_list(tmp_path, engines):
    local, _ = engines
    silent = EngineDouble(lambda request: HANG)
    silent.start()
    try:
        async with asyncio.timeout(10):
            async with over(tmp_path, local, silent, timeout=30, patience=0.3) as session:
                names = await listed(session)
                answer = await call(session, "search", {"query": "x"})
    finally:
        silent.stop()
    assert "search" in names and "letapis_status" not in names
    assert answer["engine"] == "local"


async def test_a_hung_engine_is_waited_for_twice_by_one_call(tmp_path, engines):
    local, _ = engines
    silent = EngineDouble(lambda request: HANG)
    silent.start()
    try:
        async with over(tmp_path, local, silent) as session:
            before = len(silent.seen)
            answer = await call(session, "search", {"query": "x", "engine": "global"})
            asked = silent.seen[before:]
    finally:
        silent.stop()
    assert (answer["engine"], answer["status"]) == ("global", "unavailable")
    assert asked == [TOOLS, TOOLS]  # one load of the list, which is a read and is asked twice


async def test_a_second_engine_that_wakes_up_later_stays_unannounced(tmp_path, engines):
    local, _ = engines
    awake = False

    def script(request):
        if not awake:
            return Reply.json(503, {"detail": "warming up"})
        return Reply.json(200, {"tools": [{"name": "extra", "endpoint": "/extra",
                                           "inputSchema": {"type": "object", "properties": {}}}]})

    late, told = EngineDouble(script), asyncio.Event()
    late.start()

    async def host(message) -> None:
        if isinstance(getattr(message, "root", message), types.ToolListChangedNotification):
            told.set()

    config = write_engines_config(tmp_path, {"local": local.url, "global": late.url}, "local")
    env = {"LETAPIS_SERVER_URL": unused_url(), "LETAPIS_ENGINE_POLL_SECONDS": "0.05"}
    try:
        async with proxy(config, host, env) as session:
            before = await listed(session)
            awake = True
            async with asyncio.timeout(5):
                await told.wait()
            after = await listed(session)
    finally:
        late.stop()
    assert "extra" not in before and "extra" in after


async def test_a_single_engine_answers_in_a_new_shape(tmp_path):
    engine = EngineDouble(healthy)
    engine.start()
    try:
        async with proxy(write_config(tmp_path, engine.url)) as session:
            shown = (await session.list_tools()).tools
            answer = await call(session, "search", {"query": "x"})
    finally:
        engine.stop()
    assert not [t.name for t in shown if "engine" in t.model_dump(by_alias=True)["inputSchema"].get("properties", {})]
    assert answer == SEARCH_ANSWER
