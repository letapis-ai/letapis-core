"""One tool list made of several engines': what only one of them has is shown and says whose it is."""
from __future__ import annotations

import pytest

from letapis_mcp.client import ToolList


def _list(**tools: dict) -> ToolList:
    return ToolList.from_answer({"tools": [
        {"name": name, "endpoint": f"/{name}", "description": name,
         "inputSchema": {"type": "object", "properties": properties, "required": []}}
        for name, properties in tools.items()
    ]})


def _shown(lists: dict[str, ToolList | None]) -> dict[str, dict]:
    from letapis_mcp.engines import merged_tools

    return {t["name"]: t["inputSchema"] for t in merged_tools(lists, "local")}


def test_a_parameter_only_the_other_engine_knows_is_shown_as_everyones():
    shown = _shown({
        "local": _list(recall={"query": {"type": "string", "description": "What to recall."}}),
        "global": _list(recall={"query": {"type": "string", "description": "Older words."},
                                "depth": {"type": "integer", "description": "How far."}}),
    })["recall"]["properties"]
    assert shown["query"]["description"] == "What to recall."
    assert shown["depth"]["description"] == "Only on: global. How far."


def test_a_parameter_only_the_default_engine_knows_is_shown_as_everyones():
    query = {"query": {"type": "string", "description": "What to find."}}
    newer = {"newer": {"type": "integer", "description": "Added lately."}}
    lists = {"local": _list(search={**query, **newer}), "global": _list(search=query)}
    shown = _shown(lists)["search"]["properties"]
    assert shown["newer"]["description"] == "Only on: local. Added lately."
    assert shown["query"]["description"] == "What to find."


def test_a_tool_the_default_engine_lacks_is_hidden_or_offered_there():
    shown = _shown({"local": _list(search={}), "global": _list(search={}, extra={})})
    assert shown["search"]["properties"]["engine"]["enum"] == ["local", "global", "all"]
    assert shown["search"]["required"] == []
    assert shown["extra"]["properties"]["engine"]["enum"] == ["global"]
    assert shown["extra"]["required"] == ["engine"]


def test_an_engine_that_has_not_answered_yet_loses_its_name():
    shown = _shown({"local": _list(search={}), "global": None})
    assert shown["search"]["properties"]["engine"]["enum"] == ["local", "global", "all"]


def test_a_tool_that_writes_offers_every_engine_at_once():
    shown = _shown({"local": _list(index_folder={}, search={}), "global": _list(index_folder={}, search={})})
    assert shown["index_folder"]["properties"]["engine"]["enum"] == ["local", "global"]
    assert shown["search"]["properties"]["engine"]["enum"] == ["local", "global", "all"]


@pytest.mark.parametrize(("tool", "answer", "nothing"), [
    ("search", {"results": [], "total": 0}, True),
    ("search", {"results": [{"path": "/a"}]}, False),
    ("search", {"status": "answer_too_large", "total": 15}, False),
    ("blast_radius", {"definitions": [], "callers": [], "narrowed_by": [{"by": "folder"}]}, True),
    ("blast_radius", {"definitions": [], "callers": [], "readers": [{"file": "/a"}]}, False),
    ("ena_get_context", {"content": "=== EPISODIC", "raw": {"episode_count": 0}}, True),
    ("ena_get_context", {"content": "=== EPISODIC", "raw": {"episode_count": 2}}, False),
    ("list_forgotten_documents", {"total": 0, "documents": []}, True),
    ("list_forgotten_documents", {"total": 1, "documents": [{}]}, False),
    ("index_folder", {"total": 0}, False),
])
def test_an_answer_with_nothing_in_it_is_not_told_from_one_with_something(tool, answer, nothing):
    from letapis_mcp.engines import found_nothing

    assert found_nothing(tool, answer) is nothing
