"""A set change the proxy learns while answering `tasks/get` is announced to that client.

`tasks_get` reads the engine's record through
`client.call_tool("get_operation", ...)` and returns it. The expired list is reloaded by that
call, so the proxy learns the new set here — but the notification lives in the tool-call
handler (`server.py:243`), which `tasks/get` bypasses. The agent polling a long operation
never hears that the tools changed; the change waits for some later ordinary call.

Round 2 puts the announce step behind the shared route, so every handler that reads the
engine — `tools/call`, `tasks/get`, `tasks/cancel` — announces what it learned. The pair for
«nothing changed» is `test_a_change_the_client_already_has_does_not_notify`; the pair for an
ordinary call is `test_new_tools_are_announced_when_they_arrive.py`.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from tests.e2e.engine_double import TOOLS, EngineDouble, Reply, write_config
from tests.e2e.raw_session import RawSession

pytestmark = pytest.mark.asyncio

OP_ID = "indexing-e2e-announce"
TASKS_EXT = {"io.modelcontextprotocol/tasks": {}}
INDEX = "/api/v1/files/index"
OPERATION = f"/api/v1/operations/{OP_ID}"

FIRST_REGISTRY = {"tools": [
    {"name": "index_folder", "method": "POST", "endpoint": INDEX, "description": "index a folder",
     "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}}},
    {"name": "get_operation", "method": "GET", "endpoint": OPERATION, "description": "operation state",
     "inputSchema": {"type": "object", "properties": {"operation_id": {"type": "string"}},
                     "required": ["operation_id"]}},
]}
GROWN_REGISTRY = {"tools": [
    *FIRST_REGISTRY["tools"],
    {"name": "blast_radius", "method": "GET", "endpoint": "/api/v1/graphs/x",
     "description": "who calls a symbol", "inputSchema": {"type": "object"}},
]}
RECORD = {"status": "success", "operation": {
    "op_id": OP_ID, "kind": "indexing", "status": "running", "done": False, "phase": "embedding",
    "total": 2, "processed": 1, "percent": 50.0, "current_item": None,
    "elapsed_seconds": 3.5, "eta_seconds": None, "detail": None}}


def serving(registry: dict):
    """The engine lists `registry`, answers the index call with a started operation and the
    record read with `RECORD` — the shape the real engine answers `get_operation` with."""

    def script(request) -> Reply:
        if request.path == "/api/v1/tools":
            return Reply.json(200, registry)
        if request.path == INDEX:
            return Reply.json(202, {"status": "running", "operation_id": OP_ID})
        if request.path == OPERATION:
            return Reply.json(200, RECORD)
        return Reply.json(200, {"status": "success", "results": []})

    return script


@pytest.fixture
def engine_factory():
    started: list[EngineDouble] = []

    def start(script, port: int = 0) -> EngineDouble:
        engine = EngineDouble(script, port)
        engine.start()
        started.append(engine)
        return engine

    yield start
    for engine in started:
        engine.stop()


def open_session(tmp_path: Path, engine: EngineDouble, name: str) -> RawSession:
    """One live session: discover the tasks extension, subscribe to list changes, take the list.

    `tools_ttl: 0` says the list the proxy holds is expired the moment it is loaded — this
    covers the case where, after expiry, the agent only polls a task — and the list call
    is what the proxy records as shown, so every later notification is a difference from it.

    The `subscribe` call mirrors what every real 2026-07-28 host does after discovery (the
    SDK client holds a `subscriptions/listen` stream open): at this wire the server's change
    notifications reach a client only through that stream, so a probe asserting on them has
    to be a subscriber — the channel they are delivered on is part of being the client.
    """
    session = RawSession(
        write_config(tmp_path, engine.url, tools_ttl=0), transcript=tmp_path / f"{name}.wire.jsonl"
    )
    session.discover(TASKS_EXT)
    session.subscribe(TASKS_EXT)
    session.list_tools(TASKS_EXT)
    return session


def notified(session: RawSession) -> list[str]:
    """The methods announced to this session, minus the stream's own acknowledgement.

    An ack is not an announcement: the host's client consumes it as stream framing and
    never hands it to its message handler, so counting it would assert transport noise.
    """
    return [
        n.get("method")
        for n in session.notifications
        if n.get("method") != "notifications/subscriptions/acknowledged"
    ]


def test_a_set_change_learned_while_answering_tasks_get_is_announced(tmp_path, engine_factory):
    first = engine_factory(serving(FIRST_REGISTRY))
    session = open_session(tmp_path, first, "grown")
    started = session.call_tool("index_folder", {"path": "/x"}, TASKS_EXT)
    assert started["taskId"] == OP_ID, started

    first.stop()
    engine_factory(serving(GROWN_REGISTRY), port=first.port)

    got = session.request("tasks/get", {"taskId": OP_ID, "_meta": session.meta(TASKS_EXT)})["result"]
    # The reload follows the answer, so the news arrives after it.
    deadline = time.monotonic() + 5
    while "notifications/tools/list_changed" not in notified(session) and time.monotonic() < deadline:
        time.sleep(0.05)
    session.close()

    assert got["taskId"] == OP_ID, got
    assert "notifications/tools/list_changed" in notified(session), (
        "the proxy reloaded a grown tool list while answering tasks/get and said nothing: "
        f"{json.dumps(session.notifications)}"
    )


def test_a_change_the_client_already_has_does_not_notify(tmp_path, engine_factory):
    """The pair: the same poll against an unchanged set answers the task and stays quiet."""
    first = engine_factory(serving(FIRST_REGISTRY))
    session = open_session(tmp_path, first, "quiet")
    session.call_tool("index_folder", {"path": "/x"}, TASKS_EXT)

    first.stop()
    second = engine_factory(serving(FIRST_REGISTRY), port=first.port)

    got = session.request("tasks/get", {"taskId": OP_ID, "_meta": session.meta(TASKS_EXT)})["result"]
    # Silence means something only once the reload behind the answer has happened.
    deadline = time.monotonic() + 5
    while TOOLS not in second.seen and time.monotonic() < deadline:
        time.sleep(0.05)
    session.list_tools(TASKS_EXT)
    session.close()

    assert got["taskId"] == OP_ID, got
    assert notified(session) == [], json.dumps(session.notifications)
