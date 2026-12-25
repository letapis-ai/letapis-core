"""`tasks/get` and `tasks/cancel` go to the engine named in the task's id."""
from __future__ import annotations

import pytest

from tests.e2e.engine_double import engines, write_engines_config  # noqa: F401 — the fixture
from tests.e2e.raw_session import RawSession

TASKS_EXT = {"io.modelcontextprotocol/tasks": {}}


@pytest.fixture
def ask(tmp_path, engines):  # noqa: F811
    local, other = engines
    session = RawSession(
        write_engines_config(tmp_path, {"local": local.url, "global": other.url}, "local"))
    session.discover(TASKS_EXT)
    yield lambda method, task: session.request(
        method, {"taskId": task, "_meta": session.meta(TASKS_EXT)})["result"]
    session.close()


def test_a_task_is_looked_up_on_the_default_engine(engines, ask):  # noqa: F811
    task = ask("tasks/get", "global:indexing-1")
    ask("tasks/cancel", "global:indexing-1")
    assert task["taskId"] == "global:indexing-1"
    local, other = ([path for path in e.seen if path.startswith("/op/")] for e in engines)
    assert other == ["/op/indexing-1", "/op/indexing-1", "/op/indexing-1/cancel"]
    assert local == []


def test_a_task_without_an_engine_name_comes_back_under_another_id(ask):
    assert ask("tasks/get", "indexing-1")["taskId"] == "indexing-1"
