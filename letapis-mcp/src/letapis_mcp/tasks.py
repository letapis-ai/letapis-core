"""The tasks surface: what a task-augmented call answers and what the `tasks/*` methods read.

Tasks exist on the 2026-07-28 wire only — the `io.modelcontextprotocol/tasks` extension:
on 2025-11-25 `params.task` does not turn an answer into a task, and no client of ours
sends that form, so the field is read nowhere and legacy answers stay inline.

A task's whole state is the engine's operation record, and the task id IS the operation id:
nothing is stored proxy-side, so a task survives a proxy restart and every answer is the
engine's own account. The answer shapes are spelled out in dicts named by the contract
(`taskId`, `createdAt`, `lastUpdatedAt`, `ttlMs`, `pollIntervalMs`) rather than through the
SDK's 2025-typed results, whose aliases (`ttl`, `pollInterval`) and missing `result`/`error`
fields would answer a 2026 call in 2025 shape.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from mcp import types
from mcp.shared.exceptions import MCPError

TASK_EXTENSION_ID = "io.modelcontextprotocol/tasks"

_CLIENT_CAPABILITIES_META_KEY = "io.modelcontextprotocol/clientCapabilities"

#: The spec's default when a task answers without one; also inside Claude Code's clamp range.
_POLL_INTERVAL_MS = 2000

#: The only wire tasks exist on; 2025-11-25 answers inline.
_MODERN_PROTOCOL_VERSIONS = frozenset({"2026-07-28"})

#: Statuses that answer about an existing operation without starting one: the id they carry
#: must not become a fresh task (a `conflict` from `run_operation` names the already-running op).
_NOT_A_START = ("error", "not_served", "unavailable", "engine_error", "conflict")

_OPERATION_STATUS_TO_TASK: dict[str, str] = {
    "completed": "completed",
    # A `partial` pass still produced a result and it is the answer the call would have given:
    # a task with a payload reports completed, not failed.
    "partial": "completed",
    "error": "failed",
    "cancelled": "cancelled",
    "aborted": "cancelled",
}


def _iso(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


def task_requested(meta: types.RequestParamsMeta | None, protocol_version: str | None) -> bool:
    """Whether this call asked for task-augmented execution.

    On the 2026-07-28 wire the ask is the extension named under
    `_meta["io.modelcontextprotocol/clientCapabilities"]`. Any other revision — 2025-11-25
    included — answers inline: its `params.task` field is not read.
    """
    if protocol_version not in _MODERN_PROTOCOL_VERSIONS:
        return False
    caps = (meta or {}).get(_CLIENT_CAPABILITIES_META_KEY) or {}
    return TASK_EXTENSION_ID in (caps.get("extensions") or {})


def unknown_task_error() -> MCPError:
    """-32602 with the contract's own wording: an id the engine has no record of is an
    error, not a failed task (`get_operation`'s 404 is the source)."""
    return MCPError(code=-32602, message="Failed to retrieve task: Task not found")


def _task_fields(task_id: str, operation: dict[str, Any]) -> dict[str, Any]:
    """The Task fields of a contract answer, read off the operation record.

    `createdAt`/`lastUpdatedAt` come from the record, not from the moment of the question:
    the engine sends no `started_at` in `get_operation`, so
    creation is reconstructed as `now - elapsed_seconds`; a call that only just started
    answers with the same now for both. `ttlMs` is null: retention is the engine's journal
    (last 500 records, lost at restart), not a promise the proxy can hold for an hour.
    """
    status = _OPERATION_STATUS_TO_TASK.get(str(operation.get("status")), "working")
    if operation.get("done") is False:
        status = "working"
    now = datetime.now(timezone.utc)
    elapsed = operation.get("elapsed_seconds")
    created = now - timedelta(seconds=elapsed) if isinstance(elapsed, (int, float)) else now
    fields: dict[str, Any] = {
        "taskId": operation.get("op_id") or task_id,
        "status": status,
        "createdAt": _iso(created),
        "lastUpdatedAt": _iso(now),
        "ttlMs": None,
        "pollIntervalMs": _POLL_INTERVAL_MS,
    }
    note = _progress_note(operation)
    if note is not None:
        fields["statusMessage"] = note
    return fields


def _progress_note(operation: dict[str, Any]) -> str | None:
    phase = operation.get("phase")
    percent = operation.get("percent")
    if phase is None and percent is None:
        return None
    return f"{phase or ''} {'' if percent is None else f'{percent}%'}".strip() or None


def task_for_answer(task_id: str, answer: dict[str, Any]) -> dict[str, Any]:
    """The Task fields read from a `get_operation` answer; raises on a recordless id."""
    operation = answer.get("operation")
    if answer.get("status") != "success" or not isinstance(operation, dict):
        raise unknown_task_error()
    return _task_fields(task_id, operation)


def create_task(answer: dict[str, Any]) -> dict[str, Any] | None:
    """The `tools/call` answer when the call asked for a task and the engine started one:
    `CreateTaskResult = Result & Task` — `resultType: "task"` plus the Task fields.

    None when no operation started (inline answers stay inline); the caller gates this on
    `task_requested`, so a task is only ever born on the modern wire for a declaring client.
    The engine marks a started operation with `operation_id`; the word around it differs by
    engine version (`"running"` from `run_operation`, `"success"` plus a "started in
    background" message from newer `index_folder` answers), so the ask keys on the id being
    present and the status not naming a refusal (5a19664).
    """
    op_id = answer.get("operation_id")
    if not op_id or answer.get("status") in _NOT_A_START:
        return None
    return {"resultType": "task", **_task_fields(str(op_id), answer)}


def get_task(task_id: str, answer: dict[str, Any]) -> dict[str, Any]:
    """The `tasks/get` answer: `GetTaskResult = Result & DetailedTask` — `resultType:
    "complete"` plus the Task fields, and in a terminal state what the contract adds there:
    `result` (the CallToolResult the original call would have returned) when completed,
    `error` (the operation's JSON-RPC error) when failed. A working task carries neither.
    """
    task = task_for_answer(task_id, answer)
    result: dict[str, Any] = {"resultType": "complete", **task}
    operation = answer["operation"]
    if task["status"] == "completed":
        body = operation.get("result") if isinstance(operation.get("result"), dict) else operation
        result["result"] = {
            "content": [{"type": "text", "text": json.dumps(body, indent=2, ensure_ascii=False)}]
        }
    elif task["status"] == "failed":
        error = operation.get("error")
        if isinstance(error, dict):
            code, message = error.get("code"), str(error.get("message", "operation failed"))
            # The engine names a refusal by a word (`invalid_path`); a JSON-RPC code is a number.
            if isinstance(code, str):
                message = f"{code}: {message}"
            result["error"] = {"code": code if isinstance(code, int) else -32000, "message": message}
            if "data" in error:
                result["error"]["data"] = error["data"]
        else:
            result["error"] = {"code": -32000, "message": str(error or "operation failed")}
    return result


def cancel_ack() -> dict[str, Any]:
    """The `tasks/cancel` answer: `CancelTaskResult = Result` — the contract's empty
    acknowledgement. It carries no task fields: the task's state is read through `tasks/get`,
    so the ack cannot lie about what the engine is doing."""
    return {"resultType": "complete"}
