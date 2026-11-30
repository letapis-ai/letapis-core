"""Two calls on one expired list reload it once, not twice.

R1 ADVISORY: `refresh_after` (client.py:305-308 at `8a136f2`) is decided before the tool
request is sent and the reload runs after the answer, so the number of `GET /api/v1/tools`
for one expiry depends on how the calls end — a call that answers while another is still
waiting never sees the other's reload and asks again. Round 2 moves the decision onto the
route the call actually took, where `reload_tool_list` already keeps one reload per stale
list, so the count stops depending on ordering.

The probe drives the real process: one proxy, `tools_ttl: 0` (the suite's input for
«expired» — never a wait), two `search` calls issued together. The engine answers the first
search after `0.3 s` and the second at once, so the second caller's reload is finished while
the first is still waiting — the exact ordering the review describes, given as input rather
than raced.
"""
from __future__ import annotations

import asyncio

import pytest

from tests.e2e.engine_double import (
    REGISTRY,
    SEARCH,
    TOOLS,
    EngineDouble,
    Reply,
    proxy,
    write_config,
)

pytestmark = pytest.mark.asyncio

FIRST_ANSWER_DELAY = 0.3
"""Seconds the engine holds the first `search` answer — shorter than the client's
`timeout`, so the call is slow but alive."""


class OneList:
    """Serves the registry once, answers `search` once slowly and then quickly, counts asks."""

    def __init__(self) -> None:
        self.tools_asks = 0
        self.search_asks = 0

    def __call__(self, request) -> Reply:
        if request.path == TOOLS:
            self.tools_asks += 1
            return Reply.json(200, REGISTRY)
        if request.path.startswith(SEARCH):
            self.search_asks += 1
            answer = {"status": "success", "results": [], "search": self.search_asks}
            if self.search_asks == 1:
                return Reply.json(200, answer, delay_seconds=FIRST_ANSWER_DELAY)
            return Reply.json(200, answer)
        return Reply.json(404, {"status": "error", "error": f"unscripted {request.path}"})


async def test_two_calls_on_one_expired_list_ask_for_the_list_once(tmp_path):
    engine = OneList()
    double = EngineDouble(engine)
    double.start()
    try:
        async with proxy(write_config(tmp_path, double.url, tools_ttl=0)) as session:
            before = engine.tools_asks
            answers = await asyncio.gather(
                *[session.call_tool("search", {"query": "x"}) for _ in range(2)]
            )
    finally:
        double.stop()

    assert len(answers) == 2, answers
    assert engine.search_asks == 2, f"only {engine.search_asks} calls reached the engine: {double.seen}"
    assert engine.tools_asks - before == 1, (
        f"{engine.tools_asks - before} list requests for one expiry, engine saw: {double.seen}"
    )
