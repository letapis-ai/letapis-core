"""`tasks/cancel` keeps the cancelling head's view, the way every other handler does.

A cancel is a request whose announcement has to be able to aim at the head that made it: the
handle its view carries must be the one THIS request brought. The bridge is the real one,
assembled from a settings file against the engine double; the requests are handed to its
handlers with their own session objects.
"""
from __future__ import annotations

from types import SimpleNamespace

from mcp import types

import letapis_mcp.server as srv
from tests.e2e.engine_double import TOOLS, EngineDouble, Reply, write_config
from tests.e2e.running_bridge import running_bridge
from tests.heads import Head


REGISTRY = {"tools": [
    {"name": "get_operation", "method": "GET", "endpoint": "/api/v1/operations/{operation_id}",
     "description": "operation status",
     "inputSchema": {"type": "object", "properties": {"operation_id": {"type": "string"}}}},
]}


def completed(request):
    if request.path == TOOLS:
        return Reply.json(200, REGISTRY)
    return Reply.json(200, {"status": "success",
                            "operation": {"op_id": "t1", "status": "completed"}})


def ctx_for(session) -> SimpleNamespace:
    # No headers: the view is filed under «local», which the transport's ledger never drops.
    return SimpleNamespace(session=session, meta=None, protocol_version="2025-11-25")


def test_the_cancel_request_leaves_its_own_handle_in_the_heads_view(tmp_path):
    double = EngineDouble(completed)
    double.start()
    older, newer = Head("older"), Head("newer")
    try:
        with running_bridge(write_config(tmp_path, double.url)) as bridge:
            bridge.run(srv.list_tools(ctx_for(older), None))
            assert srv._hosts["local"].session is older

            result = bridge.run(
                srv.tasks_cancel(ctx_for(newer), types.CancelTaskRequestParams(task_id="t1"))
            )

            assert result == {"resultType": "complete"}, result
            assert srv._hosts["local"].session is newer
    finally:
        double.stop()
