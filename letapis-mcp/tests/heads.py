"""Head doubles and views for the probes of «who is told»: all of it goes in as arguments."""
from __future__ import annotations

from mcp import types

import letapis_mcp.server as srv
from letapis_mcp.client import ToolList

KEPT = ToolList.from_answer({"tools": [
    {"name": "search", "endpoint": "/api/v1/search", "description": "hybrid search",
     "inputSchema": {"type": "object"}},
]})

# What a head was shown before the kept list existed: unlike it, so there is news.
OUTAGE = [types.Tool(name="letapis_status", description="down", inputSchema={"type": "object"})]


class Head:
    """A connected host's session double: counts writes, refuses the first `failures`."""

    def __init__(self, name: str, failures: int = 0) -> None:
        self.name = name
        self.notified = 0
        self.failures = failures

    async def send_tool_list_changed(self) -> None:
        if self.failures:
            self.failures -= 1
            raise RuntimeError(f"{self.name}: the write failed")
        self.notified += 1


def views(*heads: Head) -> dict:
    """A registry of the bridge's own view objects, each head shown the outage surface."""
    registry = {}
    for head in heads:
        view = srv._HostView()
        view.session, view.shown = head, OUTAGE
        registry[head.name] = view
    return registry


async def publish() -> None:
    """The listen streams' bus, with nobody listening."""
