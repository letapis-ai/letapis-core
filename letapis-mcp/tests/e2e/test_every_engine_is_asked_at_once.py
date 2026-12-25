"""`engine: "all"`, and what an answer of one engine says about the others."""
from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from tests.e2e.engine_double import (
    DROP,
    HANG,
    INDEX,
    call,
    engines,  # noqa: F401 — the fixture
    over,
)

pytestmark = pytest.mark.asyncio


async def test_all_mixes_the_answers_or_leaves_an_engine_out(tmp_path, engines):
    async with over(tmp_path, *engines) as session:
        answer = await call(session, "search", {"query": "x", "engine": "all"})
    assert answer["engine"] == "all"
    assert {name: [r["path"] for r in one["results"]] for name, one in answer["engines"].items()} == {
        "local": ["/local/a.md", "/local/b.md"], "global": ["/global/a.md", "/global/b.md"]}
    assert "not_answered" not in answer


async def test_a_silent_engine_holds_or_hides_the_answers_of_the_others(tmp_path, engines):
    _, other = engines
    other.found = HANG
    async with over(tmp_path, *engines, timeout=30, all_timeout=1) as session:
        async with asyncio.timeout(10):
            answer = await call(session, "search", {"query": "x", "engine": "all"})
    assert [r["path"] for r in answer["engines"]["local"]["results"]] == ["/local/a.md", "/local/b.md"]
    assert answer["not_answered"] == ["global"]
    assert "global" in answer["message"]


async def test_one_engine_that_breaks_the_proxy_costs_the_answers_of_the_others(tmp_path, engines):
    _, other = engines
    other.found = ["not", "an", "answer"]
    async with over(tmp_path, *engines) as session:
        answer = await call(session, "search", {"query": "x", "engine": "all"})
    assert [r["path"] for r in answer["engines"]["local"]["results"]] == ["/local/a.md", "/local/b.md"]
    assert "Unexpected proxy error asking global" in answer["engines"]["global"]["message"]
    assert answer["not_answered"] == ["global"]


async def test_a_write_goes_to_every_engine(tmp_path, engines):
    async with over(tmp_path, *engines) as session:
        answer = await call(session, "index_folder", {"path": "/w", "engine": "all"})
    assert answer["status"] == "one_engine_only"
    assert all(word in answer["message"] for word in ("index_folder", "local", "global"))
    assert all(INDEX not in engine.seen for engine in engines)


async def test_two_long_answers_outgrow_one(tmp_path, engines):
    async with over(tmp_path, *engines) as session:
        answer = await call(session, "search", {"query": "x", "limit": 15, "engine": "all"})
        await call(session, "search", {"query": "x", "limit": 3, "engine": "all"})
    assert answer["limit_per_engine"] == 10
    assert [[s["limit"] for s in engine.searches] for engine in engines] == [[10, 3], [10, 3]]


@pytest.mark.parametrize("found", [{"results": []}, DROP], ids=["nothing-found", "no-answer"])
async def test_an_empty_or_lost_answer_reads_as_nothing_anywhere(tmp_path, engines, found):
    local, _ = engines
    local.found = found
    async with over(tmp_path, *engines) as session:
        answer = await call(session, "search", {"query": "x"})
    assert "only local" in answer["elsewhere"] and "global" in answer["elsewhere"]


async def test_the_introduction_hides_the_other_engine_or_grows(tmp_path, engines):
    async with over(tmp_path, *engines) as session:
        said = session.initialize_answer.instructions
    assert all(word in said for word in ("local", "global", '"all"'))
    assert "a" * 500 in said and len(said) <= 996


async def test_an_operation_number_loses_its_engine(tmp_path, engines):
    local, other = engines
    async with over(tmp_path, *engines) as session:
        started = await call(session, "index_folder", {"path": "/w", "engine": "global"})
        number = started["operation_id"]
        followed = await call(session, "get_operation", {"operation_id": number})
        bare = await call(session, "get_operation", {"operation_id": "indexing-1"})
        torn = await call(session, "get_operation", {"operation_id": number, "engine": "local"})
        strange = await call(session, "get_operation", {"operation_id": "nas:indexing-1"})
    assert number == "global:indexing-1"
    assert started["message"] == 'stop it with cancel_operation("global:indexing-1")'
    assert (followed["engine"], followed["operation"]["op_id"]) == ("global", "global:indexing-1")
    assert (bare["engine"], bare["operation"]["op_id"]) == ("local", "local:indexing-1")
    assert torn["status"] == strange["status"] == "unknown_engine"
    assert [e.seen.count("/op/indexing-1") for e in (local, other)] == [1, 1]


async def test_a_spilled_answer_is_collected_from_another_engine(tmp_path, engines):
    _, other = engines
    other.found = {"status": "answer_too_large", "fetch_file": {"path": "/spill/1.json"}}
    async with over(tmp_path, *engines) as session:
        answer = (await call(session, "search", {"query": "x", "engine": "all"}))["engines"]["global"]
        collected = await call(session, "fetch_file", answer["fetch_file"])
    assert Path(collected["local_path"]).read_text() == "body of global"
