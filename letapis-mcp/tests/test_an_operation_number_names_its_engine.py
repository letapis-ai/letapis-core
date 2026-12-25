"""Every operation number an engine gives, wherever it stands in the answer, leads back to that engine."""
from __future__ import annotations

import pytest

from letapis_mcp.engines import Engine, Engines

NUMBER = "indexing-0a1b2c3d4e5f"


@pytest.mark.parametrize("answer", [
    # `get_operation` on a finished force_reindex: the pass it started is named in its result.
    {"status": "success", "operation": {"op_id": "force_reindex-111111111111", "done": True,
     "result": {"status": "success", "indexing_operation_id": NUMBER}}},
    # The same call while it runs: the engine's own record of the work.
    {"status": "success", "operation": {"op_id": "force_reindex-111111111111", "done": False,
     "detail": {"indexing_op_id": NUMBER}}},
    # `remove_folder` refused inside its operation: the number stands in the reason too.
    {"status": "success", "operation": {"op_id": "remove_folder-111111111111", "done": True,
     "error": f"deep_index {NUMBER} is writing over '/w'", "result": {"operation_id": NUMBER}}},
], ids=["result", "detail", "reason"])
def test_a_number_deep_in_the_answer_leads_to_the_default_engine(answer):
    engines = Engines([Engine(n, None, None, "") for n in ("local", "global")], "local")
    said = str(engines.signed(engines.by_name["global"], answer))
    assert said.count(NUMBER) == said.count(f"global:{NUMBER}") > 0


def test_a_number_given_twice_is_named_twice():
    engines = Engines([Engine(n, None, None, "") for n in ("local", "global")], "local")
    answer = engines.signed(engines.by_name["global"], {
        "operation_id": "remove-1", "op_id": "remove-1", "message": "see remove-1"})
    assert answer["message"] == "see global:remove-1"
