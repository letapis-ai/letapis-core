"""A call the engine answered successfully stays answered when the list reload fails.

Without the fix, the reload of an expired list runs inside the same `try` as
the tool request (client.py:377-381), so a `GET /api/v1/tools` that fails after the engine
already answered replaces the answer with a failure for that tool — for a long operation the
agent loses the very record it was given. The reproduction: expired list → successful tool
answer → the engine's list endpoint starts failing → the success is gone.

The fix moves the reload out of the call path into the step that follows the answer, with its
own failure handling: the answer is produced first, and a step that fails is journaled and
silent. The pair — a refresh that succeeds and announces the new set — is
`test_new_tools_are_announced_when_they_arrive.py::test_an_engine_restarted_with_a_new_tool_is_announced_on_the_next_call`.
"""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from tests.e2e.engine_double import (
    REGISTRY,
    SEARCH,
    TOOLS,
    EngineDouble,
    Reply,
    call,
    proxy,
    write_config,
)

pytestmark = pytest.mark.asyncio

SEARCH_ANSWER = {"status": "success", "results": [{"path": "a.py", "score": 0.9}]}


class DyingList:
    """The engine's list endpoint while `alive`, an HTTP 501 once it is not; `search` always fine.

    Flipping `alive` after the proxy's own startup load is the review's «the engine becomes
    unreachable» without touching the socket the tool answer travels on: the tool keeps
    answering, only the list ask starts failing.
    """

    def __init__(self) -> None:
        self.alive = True
        self.tools_asks = 0

    def __call__(self, request) -> Reply:
        if request.path == TOOLS:
            self.tools_asks += 1
            if self.alive:
                return Reply.json(200, REGISTRY)
            return Reply.json(501, {"status": "error", "error": "tools endpoint is down"})
        if request.path.startswith(SEARCH):
            return Reply.json(200, SEARCH_ANSWER)
        return Reply.json(404, {"status": "error", "error": f"unscripted {request.path}"})


def start_dying_list() -> tuple[DyingList, EngineDouble]:
    script = DyingList()
    double = EngineDouble(script)
    double.start()
    return script, double


async def test_a_successful_answer_survives_a_failed_list_refresh(tmp_path: Path):
    """`tools_ttl: 0` says the list the proxy holds is expired; the engine's list endpoint is dead."""
    script, double = start_dying_list()
    try:
        async with proxy(write_config(tmp_path, double.url, tools_ttl=0)) as session:
            script.alive = False
            asked_before = script.tools_asks
            payload = await call(session, "search", {"query": "x"})
            async with asyncio.timeout(5):
                while script.tools_asks == asked_before:
                    await asyncio.sleep(0.05)
    finally:
        double.stop()

    assert asked_before >= 1, f"the proxy never loaded the list, the probe proves nothing: {double.seen}"
    assert script.tools_asks == asked_before + 1, (
        f"the expired list was not reloaded exactly once, engine saw: {double.seen}"
    )
    assert payload == SEARCH_ANSWER, (
        f"the engine answered {SEARCH_ANSWER} and the agent got {payload}"
    )


async def test_the_same_call_keeps_its_result_envelope(tmp_path: Path):
    """The same route at the handler level: the envelope the client shows is still a result.

    The SDK wraps a dict answer in `CallToolResult`; a failure-shaped body carries `isError`,
    which is the symptom the stage's earlier rounds kept and what this round's fix removes.
    """
    script, double = start_dying_list()
    try:
        async with proxy(write_config(tmp_path, double.url, tools_ttl=0)) as session:
            script.alive = False
            result = await session.call_tool("search", {"query": "x"})
    finally:
        double.stop()

    assert not result.model_dump(by_alias=True).get("isError"), json.dumps(
        result.model_dump(by_alias=True), default=str
    )
    assert json.loads(result.content[0].text) == SEARCH_ANSWER
