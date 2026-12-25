"""`fetch_file` when no place in the cache is the proxy's to write: a refusal in words, not a search."""
from __future__ import annotations

from pathlib import Path

import pytest

from letapis_mcp.config import Config
from letapis_mcp.paths import PathHandler
from letapis_mcp.server import fetch_into_cache


class Delivers:
    """A client whose engine hands the file over."""

    async def fetch_file(self, path: str, reveal=None) -> bytes:
        return b"new"


@pytest.mark.asyncio
async def test_a_linked_aside_folder_keeps_the_download_searching_for_ever(tmp_path: Path):
    cache, other = tmp_path / "c", tmp_path / "other"
    other.mkdir()
    (cache / "w").mkdir(parents=True)
    (cache / "w" / "a.md").write_text("mine")
    (cache / ".letapis-aside").symlink_to(other)
    config = Config()
    config.paths.fetch.cache_dir = cache

    answer = await fetch_into_cache(Delivers(), PathHandler(config), "http://engine", {"path": "/w/a.md"})

    assert answer["status"] == "error", answer
    assert str(cache / ".letapis-aside") in answer["message"], answer
    assert (cache / "w" / "a.md").read_text() == "mine"
    assert list(other.iterdir()) == []
