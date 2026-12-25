"""A letapis-core dependency still warming up is guidance to the agent, not an error.

An early `isError` teaches the agent to leave letapis; the other outages are asked over the wire,
in `e2e/test_the_wire_contract_the_agent_reads.py` and `e2e/test_an_engine_failure_is_not_an_answer.py`.
"""
from __future__ import annotations

import httpx
import pytest

from letapis_mcp.client import ToolList


@pytest.mark.asyncio
async def test_client_shapes_503_as_unavailable_guidance():
    """One choke point covers every letapis-core dep that 503s during warmup."""
    from types import SimpleNamespace

    from letapis_mcp.client import letapisClient

    cfg = SimpleNamespace(server=SimpleNamespace(url="http://test", api_key=None, timeout=5, tools_ttl_seconds=30))
    c = letapisClient(cfg)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="Search service not available")

    c._client = httpx.AsyncClient(
        base_url="http://test", transport=httpx.MockTransport(handler)
    )
    c._tool_list = ToolList.from_answer(
        {"tools": [{"name": "search", "method": "POST", "endpoint": "/api/v1/search"}]}
    )

    result = await c.call_tool("search", {"query": "x"})
    assert result["status"] == "unavailable"
    assert "retry" in result["message"].lower()
