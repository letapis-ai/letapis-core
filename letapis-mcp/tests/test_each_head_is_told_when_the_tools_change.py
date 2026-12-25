"""Every connected head keeps its own view, and a changed tool set reaches each of them.

One bridge process serves many heads over streamable HTTP. The surface a head was last shown
is a fact about THAT head: telling one and not the other would leave it listing a stale set
while the proxy believes the change was announced.
"""
from __future__ import annotations

import pytest

import letapis_mcp.server as srv
from tests.heads import KEPT, Head, publish, views


@pytest.mark.asyncio
async def test_both_heads_are_told_once_and_then_hear_nothing():
    a, b = Head("head-a"), Head("head-b")
    registry = views(a, b)

    await srv._tell_heads(registry, KEPT, None, publish)
    await srv._tell_heads(registry, KEPT, None, publish)  # both views now match the engine

    assert (a.notified, b.notified) == (1, 1), (a.notified, b.notified)


@pytest.mark.asyncio
async def test_a_head_that_refused_the_notice_is_told_next_time_without_telling_the_other_twice():
    a, b = Head("head-a", failures=1), Head("head-b")
    registry = views(a, b)

    with pytest.raises(RuntimeError):
        await srv._tell_heads(registry, KEPT, None, publish)
    assert (a.notified, b.notified) == (0, 1), (a.notified, b.notified)

    await srv._tell_heads(registry, KEPT, None, publish)
    assert (a.notified, b.notified) == (1, 1), (a.notified, b.notified)
