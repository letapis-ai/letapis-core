"""`fetch_file` and `letapis_status` live in the proxy, so the engine cannot name their arguments."""
from __future__ import annotations

import json

import pytest

from tests.e2e.engine_double import (
    CONTENT,
    TOOLS,
    EngineDouble,
    NamedEngine,
    Reply,
    call,
    healthy,
    over,
    proxy,
    write_config,
)

pytestmark = pytest.mark.asyncio


@pytest.fixture
def two_engines():
    local, other = NamedEngine("local"), NamedEngine("global")
    local.start()
    other.start()
    yield local, other
    local.stop()
    other.stop()


async def _asked_of_one_engine(tmp_path, tool, arguments):
    double = EngineDouble(healthy)
    double.start()
    try:
        async with proxy(write_config(tmp_path, double.url)) as session:
            return await call(session, tool, arguments), double.seen
    finally:
        double.stop()


@pytest.mark.parametrize("arguments, said", [
    ({"path": "/w/a.md", "revel": ["/w"]}, "does not know: revel. It reads: path, reveal."),
    ({"file_path": "/w/a.md"}, "does not know: file_path. It reads: path, reveal."),
    ({"path": "/w/a.md", "engine": "global", "revel": []}, "does not know: engine, revel."),
])
async def test_a_proxy_of_one_engine_drops_an_argument_of_fetch_file(tmp_path, arguments, said):
    answer, seen = await _asked_of_one_engine(tmp_path, "fetch_file", arguments)
    assert answer["status"] == "unknown_parameter", answer
    assert said in answer["message"], answer
    assert CONTENT not in seen, seen


async def test_a_refusal_of_fetch_file_hides_that_it_takes_an_engine(tmp_path, two_engines):
    async with over(tmp_path, *two_engines) as session:
        answer = await call(session, "fetch_file", {"path": "/w/a.md", "engin": "global"})
    assert "does not know: engin. It reads: path, reveal, engine." in answer["message"], answer


async def test_an_extra_argument_keeps_the_status_from_asking_the_engine(tmp_path):
    """The tool a head recovers by: nothing it is sent changes the answer, so nothing stops it."""
    answer, _ = await _asked_of_one_engine(tmp_path, "letapis_status", {"random_string": "x"})
    assert answer["status"] == "success", answer
    assert "takes no arguments; ignored: random_string" in answer["message"], answer


async def test_naming_an_engine_keeps_the_status_from_asking_them(tmp_path, two_engines):
    async with over(tmp_path, *two_engines) as session:
        answer = await call(session, "letapis_status", {"engine": "global"})
    assert answer["status"] == "success", answer
    assert "local: " in answer["message"] and "global: " in answer["message"], answer
    assert "about every engine" in answer["message"] and "ignored" not in answer["message"], answer


async def test_an_argument_the_engine_reads_without_advertising_is_refused(tmp_path, two_engines):
    local, other = two_engines
    serve = local.script

    def unlisted(request):
        reply = serve(request)
        if request.path != TOOLS:
            return reply
        listed = json.loads(reply.body)
        listed["tools"][0]["unlisted_args"] = ["rrf_min_score"]
        return Reply.json(200, listed)

    local.script = unlisted
    async with over(tmp_path, local, other) as session:
        taken = await call(session, "search", {"query": "x", "rrf_min_score": 0.1})
        refused = await call(session, "search", {"query": "x", "rrf_min_score": 0.1, "engine": "global"})
    assert local.searches == [{"query": "x", "rrf_min_score": 0.1}], taken
    assert refused["status"] == "unknown_parameter", refused
    assert "'rrf_min_score' (only on: local)" in refused["message"], refused
