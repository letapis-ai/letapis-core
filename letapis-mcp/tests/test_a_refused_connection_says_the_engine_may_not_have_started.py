"""Nothing listening may mean the engine refused to start; the agent is told where the reason is."""
from __future__ import annotations

import httpx
import pytest

from letapis_mcp import server
from letapis_mcp.answers import engine_failure, outcome_of

URL = "http://engine:3131"


class Silent:
    """A client whose every request dies with `error`."""

    def __init__(self, error: Exception) -> None:
        self.error = error

    async def tool_list(self):
        raise self.error

    async def tool_list_now(self):
        raise self.error


async def from_status(error):
    return (await server.engine_status(Silent(error), URL, 5.0))["message"]


async def from_a_tool_call(error):
    return engine_failure(outcome_of(error), url=URL, asked_for="'search'", may_still_run=True)[
        "message"
    ]


async def from_the_outage_tool(error):
    tools = await server.tool_surface(Silent(error), URL)
    return next(t for t in tools if t.name == "letapis_status").description


PLACES = [from_status, from_a_tool_call, from_the_outage_tool]


@pytest.mark.asyncio
@pytest.mark.parametrize("place", PLACES)
async def test_a_refused_connection_names_a_refused_start_and_its_output(place):
    words = await place(httpx.ConnectError("Connection refused"))

    assert "refused to start" in words
    assert "output of the command that launched it" in words


@pytest.mark.asyncio
@pytest.mark.parametrize("place", PLACES)
async def test_an_engine_that_is_slow_is_not_called_refused_to_start(place):
    words = await place(httpx.ReadTimeout("timed out"))

    assert "refused to start" not in words
