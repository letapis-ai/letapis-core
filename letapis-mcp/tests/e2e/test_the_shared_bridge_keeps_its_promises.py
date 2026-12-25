"""The shared bridge and heads of both protocols: the one with sessions and the one without."""
from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager

import pytest
from mcp import Client, types

from tests.e2e.engine_double import (
    DROP,
    HANG,
    INDEX,
    TOOLS,
    EngineDouble,
    NamedEngine,
    Reply,
    call,
    healthy,
    over,
    proxy,
    write_config,
    write_engines_config,
)
from tests.e2e.test_the_http_bridge_serves_many_heads import Bridge, free_port

pytestmark = pytest.mark.asyncio

# "auto" asks `server/discover` and speaks 2026-07-28, as a real head does.
PROTOCOLS = ["legacy", "auto"]


@asynccontextmanager
async def head(bridge: Bridge, mode: str):
    """A head of `mode`, and the event set when it is told its tools changed."""
    told = asyncio.Event()

    async def hear(message) -> None:
        if isinstance(getattr(message, "root", message), types.ToolListChangedNotification):
            told.set()

    async with Client(f"{bridge.url}/mcp", mode=mode, message_handler=hear) as client:
        if mode == "legacy":
            yield client, told
            return
        async with client.listen(tools_list_changed=True) as changes:

            async def follow() -> None:
                async for _ in changes:
                    told.set()

            following = asyncio.create_task(follow())
            try:
                yield client, told
            finally:
                following.cancel()


@asynccontextmanager
async def serving(config, poll: str):
    bridge = Bridge(config, env={"LETAPIS_ENGINE_POLL_SECONDS": poll})
    bridge.start()
    try:
        assert await asyncio.to_thread(bridge.health, 5), "the bridge did not start in 5 s"
        yield bridge
    finally:
        bridge.kill()


async def names(client: Client) -> set[str]:
    return {tool.name for tool in (await client.list_tools(cache_mode="bypass")).tools}


@pytest.mark.parametrize("mode", PROTOCOLS)
async def test_a_head_is_left_without_tools_because_another_listed_them_first(tmp_path, mode):
    port = free_port()
    async with serving(write_config(tmp_path, f"http://127.0.0.1:{port}"), "1.5") as bridge:
        async with head(bridge, mode) as (first, told):
            assert "search" not in await names(first)
            double = EngineDouble(healthy, port=port)
            double.start()
            try:
                async with head(bridge, mode) as (second, _):
                    assert "search" in await names(second)
                    async with asyncio.timeout(8):
                        await told.wait()
                assert "search" in await names(first)
            finally:
                double.stop()


@pytest.mark.parametrize("mode", PROTOCOLS)
async def test_the_engines_account_is_lost_when_the_bridge_came_up_first(tmp_path, mode):
    port = free_port()
    account = "letapis answers by meaning."

    def script(request):
        if request.path == TOOLS:
            return Reply.json(200, {**json.loads(healthy(request).body), "instructions": account})
        return healthy(request)

    async with serving(write_config(tmp_path, f"http://127.0.0.1:{port}"), "0.2") as bridge:
        double = EngineDouble(script, port=port)
        double.start()
        try:
            # Each try is a head of its own: the account is what a head hears on connecting.
            heard = None
            async with asyncio.timeout(5):
                while heard != account:
                    await asyncio.sleep(0.2)
                    async with Client(f"{bridge.url}/mcp", mode=mode) as late:
                        heard = late.instructions
        finally:
            double.stop()


async def test_a_silent_single_engine_holds_the_start(tmp_path):
    double = EngineDouble(lambda request: HANG)
    double.start()
    config = write_config(tmp_path, double.url, timeout=30)
    config.write_text("patience_seconds: 0.2\n" + config.read_text())
    try:
        async with serving(config, "5"):
            pass
    finally:
        double.stop()


async def test_a_call_waits_for_the_silence_of_another_engine(tmp_path):
    local, other = NamedEngine("local"), EngineDouble(lambda request: HANG)
    local.start()
    other.start()
    config = write_engines_config(tmp_path, {"local": local.url, "global": other.url}, "local", timeout=30)
    config.write_text("patience_seconds: 0.6\n" + config.read_text())
    try:
        async with serving(config, "60") as bridge:
            async with Client(f"{bridge.url}/mcp", mode="auto") as client:
                await client.list_tools()
                async with asyncio.timeout(0.4):
                    await client.call_tool("search", {"query": "x"})
    finally:
        local.stop()
        other.stop()


@pytest.mark.parametrize("tool, arguments", [
    ("search", {"query": "x"}), ("fetch_file", {"path": "/w/a.md"}),
])
async def test_a_proxy_of_one_engine_takes_a_call_that_names_another(tmp_path, tool, arguments):
    double = EngineDouble(healthy)
    double.start()
    try:
        async with proxy(write_config(tmp_path, double.url)) as session:
            asked = len(double.seen)
            answer = await call(session, tool, {**arguments, "engine": "global"})
        assert answer["status"] == "unknown_parameter", answer
        assert [p for p in double.seen[asked:] if p != TOOLS] == []
    finally:
        double.stop()


async def test_the_number_of_a_conflicting_operation_loses_its_engine(tmp_path):
    local, other = NamedEngine("local"), NamedEngine("global")
    serve = other.script

    def conflict(request):
        if request.path == INDEX:
            return Reply.json(409, {"status": "conflict", "operation_id": "reindex-1a2b",
                                    "message": "already running for this target"})
        return serve(request)

    other.script = conflict
    local.start()
    other.start()
    try:
        async with over(tmp_path, local, other) as session:
            answer = await call(session, "index_folder", {"path": "/w", "engine": "global"})
        assert answer["operation_id"] == "global:reindex-1a2b", answer
    finally:
        local.stop()
        other.stop()


@pytest.mark.parametrize("engines", [1, 2])
async def test_a_hung_engine_holds_the_tool_list_and_the_status(tmp_path, engines):
    doubles = [EngineDouble(lambda request: HANG) for _ in range(engines)]
    for double in doubles:
        double.start()
    if engines == 1:
        config = write_config(tmp_path, doubles[0].url, timeout=30)
    else:
        urls = {"local": doubles[0].url, "global": doubles[1].url}
        config = write_engines_config(tmp_path, urls, "local", timeout=30)
    config.write_text("patience_seconds: 0.3\n" + config.read_text())
    try:
        async with asyncio.timeout(10):
            async with proxy(config) as session:
                names = {tool.name for tool in (await session.list_tools()).tools}
                status = await call(session, "letapis_status", {})
        assert "letapis_status" in names, names
        assert status["status"] == "unavailable", status
    finally:
        for double in doubles:
            double.stop()


async def test_a_stdio_head_is_left_without_the_account_of_a_slow_single_engine(tmp_path):
    account = "letapis answers by meaning."

    def script(request):
        if request.path == TOOLS:
            listed = {**json.loads(healthy(request).body), "instructions": account}
            return Reply.json(200, listed, delay_seconds=0.6)
        return healthy(request)

    double = EngineDouble(script)
    double.start()
    config = write_config(tmp_path, double.url, timeout=30)
    config.write_text("patience_seconds: 0.2\n" + config.read_text())
    try:
        async with proxy(config) as session:
            assert session.initialize_answer.instructions == account
    finally:
        double.stop()


async def test_a_tool_without_properties_takes_a_call_that_names_another_engine(tmp_path):
    double = EngineDouble(healthy)
    double.start()
    try:
        async with proxy(write_config(tmp_path, double.url)) as session:
            asked = len(double.seen)
            answer = await call(session, "list_folders", {"engine": "global"})
        assert answer["status"] == "unknown_parameter", answer
        assert [p for p in double.seen[asked:] if p != TOOLS] == []
    finally:
        double.stop()


def forgetting(state: dict):
    """One engine whose writes drop the connection; once `slow`, its list is late and has `extra`."""

    def script(request):
        if request.path == INDEX:
            state["slow"] = True
            return DROP
        if request.path == TOOLS and state.get("slow"):
            registry = json.loads(healthy(request).body)
            registry["tools"].append({"name": "extra", "method": "GET", "endpoint": "/extra"})
            return Reply.json(200, registry, delay_seconds=0.8)
        return healthy(request)

    return script


@asynccontextmanager
async def having_forgotten(tmp_path):
    """A head of one engine that was shown its tools, after a failed write dropped the kept list."""
    told = asyncio.Event()

    async def hear(message) -> None:
        if isinstance(getattr(message, "root", message), types.ToolListChangedNotification):
            told.set()

    double = EngineDouble(forgetting({}))
    double.start()
    config = write_config(tmp_path, double.url, timeout=30)
    config.write_text("patience_seconds: 0.3\n" + config.read_text())
    try:
        async with proxy(config, hear, {"LETAPIS_ENGINE_POLL_SECONDS": "0.2"}) as session:
            await asyncio.sleep(0.5)  # a round of the watch has seen the list, as in any live bridge
            await call(session, "index_folder", {"path": "/w"})
            yield session, told
    finally:
        double.stop()


async def test_a_late_list_of_the_only_engine_costs_the_head_its_tools(tmp_path):
    async with having_forgotten(tmp_path) as (session, told):
        names = {tool.name for tool in (await session.list_tools()).tools}
        assert "search" in names and "letapis_status" not in names, names
        async with asyncio.timeout(5):
            await told.wait()
        assert "extra" in {tool.name for tool in (await session.list_tools()).tools}


async def test_a_forgotten_list_of_the_only_engine_is_not_asked_again_until_a_call(tmp_path):
    async with having_forgotten(tmp_path) as (_, told):
        async with asyncio.timeout(5):
            await told.wait()
