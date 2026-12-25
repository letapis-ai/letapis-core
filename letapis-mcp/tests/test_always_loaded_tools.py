"""What the proxy's stderr says about the tools whose descriptions stay in the caller's window.

Which tools carry the mark is asked over the wire, in `e2e/test_the_wire_contract_the_agent_reads.py`.
The engine's tool list is the input: the client goes in as an argument.
"""
from __future__ import annotations

import pytest

import letapis_mcp.server as srv
from letapis_mcp.client import ToolList


class Serving:
    """An engine's client that lists the named tools."""

    def __init__(self, *names: str) -> None:
        self.names = names

    async def tool_list(self):
        return ToolList.from_answer({"tools": [
            {"name": n, "endpoint": f"/{n}", "inputSchema": {"type": "object"}} for n in self.names]})


@pytest.mark.asyncio
async def test_a_pinned_tool_the_engine_renamed_drops_out_in_silence(capsys):
    await srv.tool_surface(Serving("search", "blast_radius", "ena_recall"), "http://test")
    said = capsys.readouterr().err
    assert "WARNING" in said and "not served by letapis-core: ena_get_context " in said
    assert "always-loaded: blast_radius, search\n" in said


@pytest.mark.asyncio
async def test_a_healthy_engine_is_warned_about(capsys):
    await srv.tool_surface(Serving("search", "blast_radius", "ena_get_context", "list_folders"), "http://test")
    said = capsys.readouterr().err
    assert "WARNING" not in said
    assert "always-loaded: blast_radius, ena_get_context, search\n" in said


@pytest.mark.asyncio
async def test_the_startup_line_goes_quiet_when_nothing_is_pinned(capsys):
    await srv.tool_surface(Serving("list_folders"), "http://test")
    assert "always-loaded: none\n" in capsys.readouterr().err
