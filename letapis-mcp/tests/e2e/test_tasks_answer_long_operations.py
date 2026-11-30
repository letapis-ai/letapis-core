"""The 2025-11-25 wire never yields tasks: the closing-round decision says the old wire form
is dropped, no client of ours sends it, and on it `params.task` does not turn the answer into
a task — the answer stays inline, byte for byte as on cba91fa.
The task machinery itself is asserted on the modern wire in `test_tasks_on_the_2026_wire.py`.
"""
from __future__ import annotations

import json

import pytest
from mcp import types

from tests.e2e.engine_double import EngineDouble, Reply, proxy, write_config

pytestmark = pytest.mark.asyncio

OP_ID = "indexing-e2e-legacy"
REGISTRY = {
    "tools": [
        {"name": "index_folder", "method": "POST", "endpoint": "/api/v1/files/index",
         "description": "index a folder",
         "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}}}},
    ]
}
STARTED = {"status": "running", "operation_id": OP_ID}


def start_engine(tmp_path) -> EngineDouble:
    def script(request) -> Reply:
        if request.path == "/api/v1/tools":
            return Reply.json(200, REGISTRY)
        if request.path == "/api/v1/files/index":
            return Reply.json(202, STARTED)
        return Reply.json(404, {"status": "error", "error": f"unscripted {request.path}"})

    double = EngineDouble(script)
    double.start()
    return double


async def test_a_legacy_call_that_sets_the_task_field_stays_inline(tmp_path):
    """Decision above: on 2025-11-25 the `task` field must not change the answer."""
    double = start_engine(tmp_path)
    async with proxy(write_config(tmp_path, double.url)) as session:
        result = await session.send_request(
            types.CallToolRequest(
                params=types.CallToolRequestParams(
                    name="index_folder", arguments={"path": "/x"}, task=types.TaskMetadata()
                )
            ),
            types.CallToolResult,
        )
    assert json.loads(result.content[0].text) == STARTED


async def test_a_legacy_call_without_the_task_field_stays_inline(tmp_path):
    """The pair: the untouched legacy answer stays exactly the engine body."""
    double = start_engine(tmp_path)
    async with proxy(write_config(tmp_path, double.url)) as session:
        result = await session.call_tool("index_folder", {"path": "/x"})
    assert json.loads(result.content[0].text) == STARTED
