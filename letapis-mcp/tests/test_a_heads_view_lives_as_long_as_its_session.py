"""A head's view lives as long as its session — not as long as its last request.

The decision takes no clock: it is handed the ids the transport still routes. A head in that
set is told however long it was silent; a head outside it is dead and nothing is written to
it. The real transport's ledger is walked in `e2e/test_the_registry_follows_…`.
"""
from __future__ import annotations

import pytest

import letapis_mcp.server as srv
from tests.heads import KEPT, Head, publish, views


@pytest.mark.asyncio
async def test_every_head_whose_session_still_routes_is_told_and_kept():
    a, b = Head("head-a"), Head("head-b")
    registry = views(a, b)

    await srv._tell_heads(registry, KEPT, frozenset({"head-a", "head-b"}), publish)

    assert (a.notified, b.notified) == (1, 1), (a.notified, b.notified)
    assert set(registry) == {"head-a", "head-b"}, set(registry)


@pytest.mark.asyncio
async def test_a_view_whose_session_was_discarded_is_dropped_and_never_written_to():
    live, ghost = Head("head-live"), Head("ghost")
    registry = views(live, ghost)

    await srv._tell_heads(registry, KEPT, frozenset({"head-live"}), publish)

    assert (live.notified, ghost.notified) == (1, 0), (live.notified, ghost.notified)
    assert set(registry) == {"head-live"}, set(registry)


@pytest.mark.asyncio
async def test_a_ledger_that_cannot_be_read_keeps_every_view():
    a = Head("head-a")
    registry = views(a)

    await srv._tell_heads(registry, KEPT, None, publish)

    assert a.notified == 1 and set(registry) == {"head-a"}, (a.notified, set(registry))
