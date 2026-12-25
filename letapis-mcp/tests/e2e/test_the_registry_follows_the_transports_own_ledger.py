"""The bridge's registry follows the transport's own ledger on a REAL session manager.

The unit probes hand the decision a set of ids; this lets the real
StreamableHTTPSessionManager admit a session over the wire and discard it on the client's
goodbye, and watches the views follow: a view appears under the id the transport stamped
while the session routes, and departs after the goodbye reaches the transport. A rename
inside the SDK breaks this probe loudly — the product would degrade to keep-all and the
departed view would stay behind. Nothing here reads the ledger but what the wire makes
public: the key comes from the client's own request, and the departure is observed through
the announcement entry that always existed.
"""
from __future__ import annotations

import asyncio
import time

import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

import letapis_mcp.server as srv
from tests.e2e.engine_double import EngineDouble, healthy, write_config
from tests.e2e.running_bridge import running_bridge

pytestmark = pytest.mark.asyncio


@pytest.fixture
def service(tmp_path):
    double = EngineDouble(healthy)
    double.start()
    try:
        with running_bridge(write_config(tmp_path, double.url)) as running:
            yield running, double
    finally:
        double.stop()


async def test_a_view_appears_with_the_routed_session_and_departs_with_the_goodbye(service):
    running, _double = service
    url = f"{running.url}/mcp"

    before = set(srv._hosts)
    async with streamable_http_client(url) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            await session.list_tools()

            keys = set(srv._hosts) - before
            assert keys, "listing through the real transport left no view"
            # The key is the id the transport stamped, never the stdio fallback.
            assert "local" not in keys, keys

    # The goodbye reached the transport; the next walk of the registry must not carry the
    # departed head — however the announcement entry is called, the view is what is measured.
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        running.run(srv.announce_if_changed())
        if not (set(srv._hosts) & keys):
            break
        await asyncio.sleep(0.2)
    assert not (set(srv._hosts) & keys), srv._hosts