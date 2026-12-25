"""One call's broken connection replaces the pool; the calls of other heads end on the old one."""
from __future__ import annotations

import asyncio

import httpx
import pytest

from letapis_mcp.client import letapisClient
from letapis_mcp.config import Config
from letapis_mcp.engines import Engine
from tests.e2e.engine_double import (
    CONTENT,
    DROP,
    HANG,
    INDEX,
    REGISTRY,
    SEARCH,
    TOOLS,
    EngineDouble,
    Reply,
    healthy,
)

pytestmark = pytest.mark.asyncio

FOLDERS = "/api/v1/folders"
RUNNING = {"status": "running", "operation_id": "i-1"}


class HeldEngine(httpx.AsyncBaseTransport):
    """Holds every call until the probe says how it ends; counts the pools closed on it."""

    def __init__(self) -> None:
        self.closed = 0
        self.held: list[asyncio.Future[bool]] = []

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == TOOLS:
            return httpx.Response(200, json=REGISTRY)
        answered = asyncio.get_running_loop().create_future()
        self.held.append(answered)
        if not await answered:
            raise httpx.ReadError("broken", request=request)
        return httpx.Response(200, json=RUNNING)

    async def aclose(self) -> None:
        self.closed += 1

    async def arrived(self, count: int) -> None:
        async with asyncio.timeout(5):
            while len(self.held) < count:
                await asyncio.sleep(0)


def write(client: letapisClient) -> asyncio.Task:
    return asyncio.create_task(client.call_tool("index_folder", {"path": "/w"}))


async def held_client() -> tuple[letapisClient, HeldEngine]:
    engine = HeldEngine()
    client = letapisClient(Config(), transport=engine)
    await client.start()
    await client.tool_list()
    return client, engine


async def test_a_broken_connection_cuts_the_write_of_another_head():
    def script(request):
        if request.path == FOLDERS:
            return DROP
        if request.path == INDEX:
            return Reply.json(200, RUNNING, delay_seconds=0.3)
        return healthy(request)

    double = EngineDouble(script)
    double.start()
    config = Config()
    config.server.url = double.url
    try:
        async with letapisClient(config) as client:
            await client.tool_list()
            other = write(client)
            async with asyncio.timeout(5):
                while INDEX not in double.seen:
                    await asyncio.sleep(0.01)
            await client.call_tool("list_folders", {})
            assert await other == RUNNING
    finally:
        double.stop()


async def test_the_old_pool_is_closed_under_a_call_or_left_open_after_it():
    client, engine = await held_client()
    other, broken = write(client), write(client)
    await engine.arrived(2)
    engine.held[1].set_result(False)
    with pytest.raises(httpx.ReadError):
        await broken
    assert engine.closed == 0
    engine.held[0].set_result(True)
    assert await other == RUNNING
    assert engine.closed == 1
    await client.stop()


async def test_a_second_failure_on_the_old_pool_replaces_the_fresh_one_too():
    client, engine = await held_client()
    first, second = write(client), write(client)
    await engine.arrived(2)
    engine.held[0].set_result(False)
    with pytest.raises(httpx.ReadError):
        await first
    await client.tool_list()
    on_fresh = write(client)
    await engine.arrived(3)
    engine.held[1].set_result(False)
    with pytest.raises(httpx.ReadError):
        await second
    engine.held[2].set_result(True)
    assert await on_fresh == RUNNING
    assert engine.closed == 1
    await client.stop()


async def test_stop_waits_for_the_calls_of_an_old_pool_or_leaves_it_open():
    client, engine = await held_client()
    other, broken = write(client), write(client)
    await engine.arrived(2)
    engine.held[1].set_result(False)
    with pytest.raises(httpx.ReadError):
        await broken
    await asyncio.wait_for(client.stop(), 1)
    assert engine.closed == 2
    other.cancel()


async def test_dead_connections_left_by_a_restart_are_waited_out_one_by_one():
    def script(request):
        if request.path == SEARCH:
            return Reply.json(200, {"results": []}, delay_seconds=0.1)
        return healthy(request)

    double = EngineDouble(script)
    double.start()
    config = Config()
    config.server.url = double.url
    config.server.timeout = 0.5
    try:
        async with letapisClient(config) as client:
            await client.tool_list()
            search = lambda: client.call_tool("search", {"query": "x"})
            await asyncio.gather(search(), search(), search())
            double.go_stale()
            assert await search() == {"results": []}
            asked = len(double.seen)
            for _ in range(2):
                assert await search() == {"results": []}
            # A call that met a dead connection would have asked twice.
            assert double.seen[asked:].count(SEARCH) == 2
    finally:
        double.stop()


async def test_a_list_load_left_on_a_dead_connection_holds_every_head():
    registry_asks = {"n": 0}

    def script(request):
        if request.path == TOOLS:
            registry_asks["n"] += 1
            if registry_asks["n"] == 2:
                return HANG
        if request.path == FOLDERS:
            return DROP
        return healthy(request)

    double = EngineDouble(script)
    double.start()
    config = Config()
    config.server.url = double.url
    config.server.timeout = 30
    try:
        async with letapisClient(config) as client:
            held = await client.tool_list()
            reload = asyncio.create_task(client.reload_tool_list(held))
            async with asyncio.timeout(5):
                while registry_asks["n"] < 2:
                    await asyncio.sleep(0.01)
                await client.call_tool("list_folders", {})
                assert await client.call_tool("search", {"query": "x"}) == {"status": "success", "results": []}
            reload.cancel()
    finally:
        double.stop()


class LateList(HeldEngine):
    """Holds the list requests too: each is answered with the tool name the probe gives it."""

    def __init__(self) -> None:
        super().__init__()
        self.lists: list[asyncio.Future[str]] = []

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.path != TOOLS:
            return await super().handle_async_request(request)
        answered = asyncio.get_running_loop().create_future()
        self.lists.append(answered)
        name = await answered
        return httpx.Response(200, json={"tools": [
            {"name": name, "method": "POST", "endpoint": INDEX, "inputSchema": {"type": "object"}}
        ]})


async def test_the_late_answer_of_a_load_left_behind_replaces_the_fresh_list():
    engine = LateList()
    client = letapisClient(Config(), transport=engine)
    await client.start()
    async with asyncio.timeout(5):
        first = asyncio.create_task(client.tool_list_now())
        while not engine.lists:
            await asyncio.sleep(0)
        engine.lists[0].set_result("index_folder")
        await first
        left_behind = asyncio.create_task(client.tool_list_now())
        while len(engine.lists) < 2:
            await asyncio.sleep(0)
        broken = write(client)
        await engine.arrived(1)
        engine.held[0].set_result(False)
        with pytest.raises(httpx.ReadError):
            await broken
        fresh = asyncio.create_task(client.tool_list_now())
        while len(engine.lists) < 3:
            await asyncio.sleep(0)
        engine.lists[2].set_result("new_tool")
        await fresh
        engine.lists[1].set_result("old_tool")
        await left_behind
    assert "new_tool" in client.kept_tool_list().routes
    await client.stop()


@pytest.mark.parametrize("what", ["fetch_file", "tool list"])
async def test_a_read_that_met_a_dead_connection_is_not_asked_again(what):
    path = CONTENT if what == "fetch_file" else TOOLS
    asks = {"n": 0}

    def script(request):
        if request.path == path:
            asks["n"] += 1
            if asks["n"] == 1:
                return DROP
        return healthy(request)

    double = EngineDouble(script)
    double.start()
    config = Config()
    config.server.url = double.url
    try:
        async with letapisClient(config) as client:
            if what == "fetch_file":
                assert await client.fetch_file("/w/a.md") == b"file body"
            else:
                assert "search" in (await client.tool_list()).routes
    finally:
        double.stop()


async def test_the_answer_waits_for_the_reload_of_an_expired_list():
    registry_asks = {"n": 0}

    def script(request):
        if request.path == TOOLS:
            registry_asks["n"] += 1
            if registry_asks["n"] > 1:
                return HANG
        return healthy(request)

    double = EngineDouble(script)
    double.start()
    config = Config()
    config.server.url = double.url
    config.server.timeout = 30
    config.server.tools_ttl_seconds = 0
    try:
        async with letapisClient(config) as client:
            held = await client.tool_list()
            engine = Engine("local", client, None, double.url)
            from letapis_mcp import server

            async with asyncio.timeout(2):
                await server.after_answer(engine, {"status": "success"}, "tools/call search", held)
            if stop_following := getattr(server, "stop_following", None):
                await stop_following()
    finally:
        double.stop()


class SilentEngine(httpx.AsyncBaseTransport):
    """Never answers in time, and keeps the term each request for `path` was given."""

    def __init__(self, path: str) -> None:
        self.path = path
        self.terms: list[float] = []

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.path != self.path:
            return httpx.Response(200, json=REGISTRY)
        self.terms.append(request.extensions["timeout"]["read"])
        raise httpx.ReadTimeout("silent", request=request)


async def test_the_repeated_list_load_waits_a_whole_term_of_a_silent_engine():
    engine = SilentEngine(TOOLS)
    client = letapisClient(Config(), transport=engine)
    await client.start()
    with pytest.raises(httpx.ReadTimeout):
        await client.tool_list()
    assert engine.terms == [60, 5]
    await client.stop()


async def test_the_repeated_search_is_cut_to_the_term_of_the_list():
    engine = SilentEngine(SEARCH)
    client = letapisClient(Config(), transport=engine)
    await client.start()
    await client.call_tool("search", {"query": "x"})
    assert engine.terms == [60, 60]
    await client.stop()


async def test_a_failure_on_a_replaced_pool_forgets_the_fresh_list():
    client, engine = await held_client()
    async with asyncio.timeout(5):
        first, second = write(client), write(client)
        await engine.arrived(2)
        engine.held[0].set_result(False)
        with pytest.raises(httpx.ReadError):
            await first
        fresh = await client.tool_list()
        engine.held[1].set_result(False)
        with pytest.raises(httpx.ReadError):
            await second
    assert client.kept_tool_list() is fresh
    await client.stop()


async def test_no_term_for_the_engine_breaks_the_repeated_list_load():
    asks = {"n": 0}

    def script(request):
        if request.path == TOOLS:
            asks["n"] += 1
            if asks["n"] == 1:
                return DROP
        return healthy(request)

    double = EngineDouble(script)
    double.start()
    config = Config()
    config.server.url = double.url
    config.server.timeout = None
    try:
        async with letapisClient(config) as client:
            assert "search" in (await client.tool_list()).routes
    finally:
        double.stop()
