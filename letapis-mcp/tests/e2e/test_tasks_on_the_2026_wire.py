"""Tasks on the 2026-07-28 wire (121.3 closing round): every answer shape is asserted against
the contract text, not against our code.

Contract quotes (ext-tasks specification 2026-07-28, the file named in the R1 review):
- Task fields: `"taskId: string"`, `"status: \"working\" | \"input_required\" | \"completed\"
  | \"cancelled\" | \"failed\""`, `"createdAt: string"`, `"lastUpdatedAt: string"`,
  `"ttlMs: number | null"` mandatory; `"statusMessage?"`, `"pollIntervalMs?"` optional.
- tools/call as a task: `"type CreateTaskResult = Result & Task"`; `Servers MUST set resultType
  to "task"` for that response shape.
- tasks/get: `"type GetTaskResult = Result & DetailedTask"`, `resultType` MUST be `"complete"`;
  `"for finished work ... a result field containing the final result of the task"`; `"the error
  field MUST contain that JSON-RPC error"` (for failed work).
- tasks/cancel: `"type CancelTaskResult = Result; // empty acknowledgement"`, `the server MUST
  acknowledge the request with an empty result`.
- unknown id: `"Invalid or nonexistent taskId: -32602 (Invalid params)"`, e.g. `"message":
  "Failed to retrieve task: Task not found"`.
- `tasks/result` does not exist in this revision (methods are tasks/get, tasks/update, tasks/cancel).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.e2e.engine_double import EngineDouble, Reply, write_config
from tests.e2e.raw_session import RawSession

pytestmark = pytest.mark.asyncio

OP_ID = "indexing-e2e2026aaa"
TASKS_EXT = {"io.modelcontextprotocol/tasks": {}}
REGISTRY = {
    "tools": [
        {"name": "index_folder", "method": "POST", "endpoint": "/api/v1/files/index",
         "description": "index a folder",
         "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}}},
        {"name": "get_operation", "method": "GET", "endpoint": "/api/v1/operations/{operation_id}",
         "description": "operation state",
         "inputSchema": {"type": "object", "properties": {"operation_id": {"type": "string"}},
                         "required": ["operation_id"]}},
        {"name": "cancel_operation", "method": "POST",
         "endpoint": "/api/v1/operations/{operation_id}/cancel", "description": "cancel",
         "inputSchema": {"type": "object", "properties": {"operation_id": {"type": "string"}},
                         "required": ["operation_id"]}},
    ]
}


def record(**over) -> dict:
    base = {"op_id": OP_ID, "kind": "indexing", "status": "running", "done": False,
            "phase": "embedding", "total": 2, "processed": 1, "percent": 50.0,
            "current_item": None, "elapsed_seconds": 3.5, "eta_seconds": None,
            "detail": {"path": "/x", "trigger": "manual"}}
    base.update(over)
    return base


def start_engine(tmp_path: Path, *, index: Reply | None = None, operation: Reply | None = None,
                 cancel: Reply | None = None) -> EngineDouble:
    index = index or Reply.json(202, {"status": "running", "operation_id": OP_ID})

    def script(request) -> Reply:
        if request.path == "/api/v1/tools":
            return Reply.json(200, REGISTRY)
        if request.path == "/api/v1/files/index":
            return index
        if request.path == f"/api/v1/operations/{OP_ID}":
            return operation if operation is not None else Reply.json(
                200, {"status": "success", "operation": record()})
        if request.path == f"/api/v1/operations/{OP_ID}/cancel":
            return cancel or Reply.json(200, {"status": "cancelling", "op_id": OP_ID})
        return Reply.json(404, {"status": "error", "error": f"unscripted path {request.path}"})

    double = EngineDouble(script)
    double.start()
    return double


async def open_session(tmp_path: Path, double: EngineDouble, name: str):
    session = RawSession(write_config(tmp_path, double.url),
                         transcript=tmp_path / f"{name}.wire.jsonl")
    session.discover(TASKS_EXT)
    return session


async def test_the_server_advertises_the_tasks_extension_on_the_modern_wire(tmp_path):
    double = start_engine(tmp_path)
    session = await open_session(tmp_path, double, "discover")
    caps = session.discover(TASKS_EXT)["capabilities"]
    session.close()
    # spec: the extension is advertised under capabilities.extensions with the id
    assert caps.get("extensions") == TASKS_EXT, caps


async def test_a_started_operation_answers_with_the_create_task_result_shape(tmp_path):
    double = start_engine(tmp_path)
    session = await open_session(tmp_path, double, "create")
    answer = session.call_tool("index_folder", {"path": "/x"}, TASKS_EXT)
    session.close()
    # spec: CreateTaskResult = Result & Task; resultType MUST be "task"
    assert answer["resultType"] == "task", answer
    assert answer["taskId"] == OP_ID
    assert answer["status"] == "working"
    assert answer["ttlMs"] is None
    assert "createdAt" in answer and "lastUpdatedAt" in answer
    assert answer["pollIntervalMs"] == 2000


async def test_tasks_get_on_a_completed_task_carries_the_result(tmp_path):
    double = start_engine(tmp_path, operation=Reply.json(
        200, {"status": "success", "operation": record(status="completed", done=True,
                                                        result={"indexed": 2})}))
    session = await open_session(tmp_path, double, "get-completed")
    got = session.request("tasks/get", {"taskId": OP_ID, "_meta": session.meta(TASKS_EXT)})["result"]
    session.close()
    # spec: GetTaskResult = Result & DetailedTask; resultType MUST be "complete";
    # "for finished work ... a result field containing the final result of the task"
    assert got["resultType"] == "complete", got
    assert got["status"] == "completed"
    assert json.loads(got["result"]["content"][0]["text"]) == {"indexed": 2}


async def test_tasks_get_on_a_working_task_carries_neither_result_nor_error(tmp_path):
    double = start_engine(tmp_path)
    session = await open_session(tmp_path, double, "get-working")
    got = session.request("tasks/get", {"taskId": OP_ID, "_meta": session.meta(TASKS_EXT)})["result"]
    session.close()
    # spec: result and error appear in terminal states only
    assert got["status"] == "working", got
    assert "result" not in got and "error" not in got, got


async def test_tasks_get_on_a_failed_task_carries_the_error(tmp_path):
    double = start_engine(tmp_path, operation=Reply.json(
        200, {"status": "success", "operation": record(
            status="error", done=True, result=None, error={"message": "kaboom"})}))
    session = await open_session(tmp_path, double, "get-failed")
    got = session.request("tasks/get", {"taskId": OP_ID, "_meta": session.meta(TASKS_EXT)})["result"]
    session.close()
    # spec: "the error field MUST contain that JSON-RPC error"
    assert got["status"] == "failed", got
    assert got["error"]["message"] == "kaboom", got


async def test_an_unknown_task_id_is_a_jsonrpc_invalid_params_error(tmp_path):
    double = start_engine(tmp_path, operation=Reply.json(
        404, {"status": "error", "detail": "unknown operation: indexing-0000000000"}))
    session = await open_session(tmp_path, double, "get-unknown")
    response = session.request("tasks/get",
                               {"taskId": "indexing-0000000000", "_meta": session.meta(TASKS_EXT)})
    session.close()
    # spec: "Invalid or nonexistent taskId: -32602 (Invalid params)", e.g.
    # "message": "Failed to retrieve task: Task not found"
    assert "result" not in response, response
    assert response["error"]["code"] == -32602, response
    assert "Task not found" in response["error"]["message"], response


async def test_cancel_of_a_running_operation_is_an_empty_ack_and_the_task_stays_working(tmp_path):
    double = start_engine(tmp_path)  # operation answers running; cancel answers cancelling
    session = await open_session(tmp_path, double, "cancel-running")
    session.call_tool("index_folder", {"path": "/x"}, TASKS_EXT)
    ack = session.request("tasks/cancel", {"taskId": OP_ID, "_meta": session.meta(TASKS_EXT)})["result"]
    # spec: CancelTaskResult = Result; "the server MUST acknowledge the request with an
    # empty result" — an ack carries no task fields. `Result` itself is `resultType` plus
    # the standard `_meta` the SDK serializes into every result (serverInfo); anything
    # beyond the two — taskId, status, dates — would make the ack lie about the task.
    assert set(ack) <= {"resultType", "_meta"}, ack
    assert ack["resultType"] == "complete", ack
    got = session.request("tasks/get", {"taskId": OP_ID, "_meta": session.meta(TASKS_EXT)})["result"]
    session.close()
    # decision: the engine's `cancelling` maps to `working`, not `cancelled`
    assert got["status"] == "working", got
    assert f"/api/v1/operations/{OP_ID}/cancel" in double.seen


async def test_cancel_of_a_finished_operation_leaves_the_task_completed(tmp_path):
    double = start_engine(tmp_path, operation=Reply.json(
        200, {"status": "success", "operation": record(status="completed", done=True,
                                                        result={"indexed": 2})}),
        cancel=Reply.json(404, {"status": "error", "detail": "unknown operation"}))
    session = await open_session(tmp_path, double, "cancel-done")
    ack = session.request("tasks/cancel", {"taskId": OP_ID, "_meta": session.meta(TASKS_EXT)})["result"]
    got = session.request("tasks/get", {"taskId": OP_ID, "_meta": session.meta(TASKS_EXT)})["result"]
    session.close()
    # decision: an operation that already finished keeps its task as completed/failed — a
    # cancel does not rewrite what happened — and a finished op is not sent to cancel_operation
    # (the `_meta` allowance is the same as in the running-cancel probe: the SDK's standard
    # result envelope, not a task field)
    assert set(ack) <= {"resultType", "_meta"}, ack
    assert ack["resultType"] == "complete", ack
    assert got["status"] == "completed" and "result" in got, got
    assert "/api/v1/operations/" not in "".join(double.seen) or \
        f"/api/v1/operations/{OP_ID}/cancel" not in double.seen, double.seen
