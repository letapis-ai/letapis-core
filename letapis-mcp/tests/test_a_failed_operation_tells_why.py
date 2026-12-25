"""`tasks/get` on an operation the engine ended in an error: the head hears the reason."""
from __future__ import annotations

from letapis_mcp import tasks


def test_an_error_named_by_a_word_is_lost_to_the_head():
    error = {"message": "Path not found: /w", "code": "invalid_path"}
    operation = {"op_id": "indexing-1", "status": "error", "done": True, "error": error}
    answer = tasks.get_task("indexing-1", {"status": "success", "operation": operation})
    assert answer["status"] == "failed"
    assert answer["error"]["code"] == -32000
    assert answer["error"]["message"] == "invalid_path: Path not found: /w"
