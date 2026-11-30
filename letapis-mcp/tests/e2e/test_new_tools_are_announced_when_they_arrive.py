"""Does the proxy notice a tool set that arrived while the agent was silent?

The first question here: the engine is restarted under a kept-alive client — the old double
is shut down with the proxy's connection still open to it, and a new double answers on the
same address with one tool added. The agent's next call then meets a dead keep-alive socket
— a `TransportError` that is not a `ConnectError` (client.py:372-375 forgets the tool list
only on `ConnectError`) — so the hypothesis says the call succeeds on a rebuilt pool while
the list stays as it was and nothing is announced.

Run history: at `b0e8941` the first probe was red (`db75ea4`), and the plain forget-on-error
fix left it red (`0f93a2f`, reason in the IMPL: httpcore recovers clean closes without an
error). The branch now carries the revised decision — the list has a ttl (`server.
tools_ttl_seconds`, default 30 s) and an expired list is reloaded behind the call that
follows it — and the four entries here cover the decision's own pairings: the ttl is set by
input (`tools_ttl`), never by waiting: `0` for the probes that must see the list expired,
`3600` for the ones that must see it fresh.
"""
from __future__ import annotations

import asyncio

import pytest
from mcp import types

from tests.e2e.engine_double import (
    REGISTRY,
    TOOLS,
    EngineDouble,
    Reply,
    call,
    healthy,
    listed,
    proxy,
    write_config,
)

pytestmark = pytest.mark.asyncio

DEADLINE = 3.0
"""Seconds the host waits for a notification that must come."""
QUIET = 0.5
"""Seconds the host listens for a notification that must not come."""

ADDED = {
    "name": "get_operation",
    "method": "GET",
    "endpoint": "/api/v1/operation",
    "inputSchema": {"type": "object", "properties": {"operation_id": {"type": "string"}}},
}
GROWN = {"tools": [*REGISTRY["tools"], ADDED]}


@pytest.fixture
def engine():
    doubles: list[EngineDouble] = []

    def start(script, port: int = 0) -> EngineDouble:
        double = EngineDouble(script, port)
        double.start()
        doubles.append(double)
        return double

    yield start
    for double in doubles:
        double.stop()


class Host:
    """What the host is told unasked: list-changed notifications, counted, with an event to wait on."""

    def __init__(self) -> None:
        self.list_changed = 0
        self.heard_one = asyncio.Event()

    async def __call__(self, message) -> None:
        if isinstance(getattr(message, "root", message), types.ToolListChangedNotification):
            self.list_changed += 1
            self.heard_one.set()

    async def waits_for_one(self) -> bool:
        try:
            await asyncio.wait_for(self.heard_one.wait(), DEADLINE)
        except asyncio.TimeoutError:
            return False
        return True

    async def hears_none(self) -> bool:
        try:
            await asyncio.wait_for(self.heard_one.wait(), QUIET)
        except asyncio.TimeoutError:
            return True
        return False


def serving(registry: dict):
    """The engine lists `registry` on `/api/v1/tools` and answers everything else healthily."""

    def script(request):
        if request.path == TOOLS:
            return Reply.json(200, registry)
        return healthy(request)

    return script


def closing(registry: dict):
    """Like `serving`, but the answer to `/api/v1/tools` ends the connection: the server's
    clean close of an idle socket — the case no `TransportError` branch in the proxy sees."""

    def script(request):
        if request.path == TOOLS:
            return Reply.json_closing(200, registry)
        return healthy(request)

    return script


async def test_an_engine_restarted_with_a_new_tool_is_announced_on_the_next_call(
    tmp_path, engine
):
    first = engine(serving(REGISTRY))
    host = Host()
    async with proxy(write_config(tmp_path, first.url, tools_ttl=0), host) as session:
        first.stop()
        engine(serving(GROWN), port=first.port)
        payload = await call(session, "search", {"query": "x"})
        told = await host.waits_for_one()
        shown = await listed(session)
    assert payload.get("status") == "success", payload
    assert told, (
        "the engine restarted with a new tool, the agent called once and was never told; "
        f"still shown: {sorted(shown)}"
    )
    assert "get_operation" in shown, shown


async def test_an_engine_restarted_with_the_same_set_is_not_announced(tmp_path, engine):
    first = engine(serving(REGISTRY))
    host = Host()
    async with proxy(write_config(tmp_path, first.url, tools_ttl=3600), host) as session:
        first.stop()
        engine(serving(REGISTRY), port=first.port)
        payload = await call(session, "search", {"query": "x"})
        quiet = await host.hears_none()
        shown = await listed(session)
    assert payload.get("status") == "success", payload
    assert quiet, f"{host.list_changed} notifications after a restart that changed nothing"
    assert {t["name"] for t in REGISTRY["tools"]} <= shown, shown


async def test_an_engine_restarted_behind_a_cleanly_closed_idle_connection_is_announced(
    tmp_path, engine
):
    """The wrong-if case, in plain words: what must not happen once the fix is in.

    The first double ends the connection the proxy is holding with a full answer and a
    server-side close, then restarts (B answers the same address with the grown registry).
    The proxy's next call opens a fresh connection without any error on the old one, so
    only something that reloads on more than the raised exception learns the new set.
    """
    first = engine(closing(REGISTRY))
    host = Host()
    async with proxy(write_config(tmp_path, first.url, tools_ttl=0), host) as session:
        first.stop()
        engine(serving(GROWN), port=first.port)
        payload = await call(session, "search", {"query": "x"})
        told = await host.waits_for_one()
        shown = await listed(session)
    assert payload.get("status") == "success", payload
    assert told, (
        "the engine restarted behind a clean close, the agent called once and was never "
        f"told; still shown: {sorted(shown)}"
    )
    assert "get_operation" in shown, shown


async def test_a_call_before_the_expiry_does_not_reload_the_list(tmp_path, engine):
    """The ttl's own pair: a call arriving while the kept list is fresh must not ask
    `/api/v1/tools` again — reloading is only for expired lists and failed connections."""
    first = engine(serving(REGISTRY))
    host = Host()
    async with proxy(write_config(tmp_path, first.url, tools_ttl=3600), host) as session:
        before = first.seen.count(TOOLS)
        payload = await call(session, "search", {"query": "x"})
        quiet = await host.hears_none()
        after = first.seen.count(TOOLS)
    assert payload.get("status") == "success", payload
    assert after == before, f"the fresh list was reloaded: {before} -> {after}"
    assert quiet, f"{host.list_changed} notifications from a call on a fresh list"
