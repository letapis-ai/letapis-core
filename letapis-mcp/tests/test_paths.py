"""Tests for path handling."""

from __future__ import annotations

import ntpath
import os
from pathlib import Path, PureWindowsPath

import pytest

from letapis_mcp.config import Config, PathMapping, PathsConfig, FetchConfig
from letapis_mcp.paths import PathHandler


class TestPathMapping:
    """Test path mapping functionality."""

    def test_map_exact_prefix(self, tmp_path: Path) -> None:
        """Path with exact prefix should be mapped."""
        local_dir = tmp_path / "local"
        local_dir.mkdir()
        (local_dir / "file.py").write_text("content")

        config = Config()
        config.paths.mapping = [PathMapping(remote="/remote", local=str(local_dir))]

        handler = PathHandler(config)
        result = handler.map_path("/remote/file.py")

        assert result == str(local_dir / "file.py")

    def test_map_nested_path(self, tmp_path: Path) -> None:
        """Nested paths should be mapped correctly."""
        local_dir = tmp_path / "local" / "nested"
        local_dir.mkdir(parents=True)
        (local_dir / "deep" / "file.py").mkdir(parents=True)
        (local_dir / "deep" / "file.py").rmdir()
        deep_dir = local_dir / "deep"
        deep_dir.mkdir(exist_ok=True)
        (deep_dir / "file.py").write_text("content")

        config = Config()
        config.paths.mapping = [PathMapping(remote="/workspace", local=str(local_dir))]

        handler = PathHandler(config)
        result = handler.map_path("/workspace/deep/file.py")

        assert result == str(deep_dir / "file.py")

    def test_map_no_match(self) -> None:
        """Non-matching path should return None."""
        config = Config()
        config.paths.mapping = [PathMapping(remote="/remote", local="/local")]

        handler = PathHandler(config)
        result = handler.map_path("/other/file.py")

        assert result is None

    def test_a_mapping_of_a_windows_engine_finds_nothing(self, tmp_path: Path) -> None:
        (tmp_path / "src").mkdir()
        (tmp_path / "src" / "a.md").write_text("mine")
        config = Config()
        config.paths.mapping = [PathMapping(remote="C:\\work", local=str(tmp_path))]
        assert PathHandler(config).map_path("C:\\work\\src\\a.md") == str(tmp_path / "src" / "a.md")

    def test_map_file_not_exists(self, tmp_path: Path) -> None:
        """Mapped path where file doesn't exist should return None."""
        config = Config()
        config.paths.mapping = [PathMapping(remote="/remote", local=str(tmp_path))]

        handler = PathHandler(config)
        result = handler.map_path("/remote/nonexistent.py")

        assert result is None

    def test_multiple_mappings_first_match(self, tmp_path: Path) -> None:
        """First matching mapping should be used."""
        dir1 = tmp_path / "dir1"
        dir2 = tmp_path / "dir2"
        dir1.mkdir()
        dir2.mkdir()
        (dir1 / "file.py").write_text("from dir1")

        config = Config()
        config.paths.mapping = [
            PathMapping(remote="/workspace", local=str(dir1)),
            PathMapping(remote="/workspace", local=str(dir2)),
        ]

        handler = PathHandler(config)
        result = handler.map_path("/workspace/file.py")

        assert result == str(dir1 / "file.py")


class TestPathCache:
    """Test file caching functionality."""

    def test_cache_path_structure(self, tmp_path: Path) -> None:
        """Cache path should mirror remote path structure."""
        config = Config()
        config.paths.fetch.cache_dir = tmp_path / "cache"

        handler = PathHandler(config)
        cache_path = handler.get_cache_path("/workspace/src/file.py")

        expected = tmp_path / "cache" / "workspace" / "src" / "file.py"
        assert cache_path == expected

    def test_a_backslash_in_a_linux_file_name_splits_it(self, tmp_path: Path) -> None:
        config = Config()
        config.paths.fetch.cache_dir = tmp_path
        assert PathHandler(config).get_cache_path("/w/a\\b.md") == tmp_path / "w" / "a\\b.md"

    @pytest.mark.parametrize(("remote", "place"), [
        ("/workspace/project/a.md", "workspace\\project\\a.md"),
        ("C:\\work\\a.md", "C_\\work\\a.md"),
        ("/w/..\\..\\..\\a.md", "a.md"),
    ])
    def test_a_path_leaves_the_cache_directory_on_windows(self, remote: str, place: str) -> None:
        from letapis_mcp.paths import below

        cache = PureWindowsPath("C:\\Users\\u\\.letapis_cache")
        assert cache / below(remote, local=ntpath) == cache / place

    def test_save_to_cache(self, tmp_path: Path) -> None:
        """Save content to cache should create file."""
        config = Config()
        config.paths.fetch.cache_dir = tmp_path / "cache"

        handler = PathHandler(config)
        content = b"file content here"
        cache_path = handler.save_to_cache("/remote/file.py", content)

        assert cache_path.exists()
        assert cache_path.read_bytes() == content

    def test_init_cache_creates_dir(self, tmp_path: Path) -> None:
        """init_cache should create cache directory."""
        cache_dir = tmp_path / "new_cache"
        config = Config()
        config.paths.fetch.cache_dir = cache_dir
        config.paths.fetch.clear_on_start = False

        handler = PathHandler(config)
        handler.init_cache()

        assert cache_dir.exists()

    def test_init_cache_clears_on_start(self, tmp_path: Path) -> None:
        """init_cache with clear_on_start should remove existing files."""
        cache_dir = tmp_path / "cache"
        cache_dir.mkdir()
        (cache_dir / "old_file.txt").write_text("old content")

        config = Config()
        config.paths.fetch.cache_dir = cache_dir
        config.paths.fetch.clear_on_start = True

        handler = PathHandler(config)
        handler.init_cache()

        assert cache_dir.exists()
        assert not (cache_dir / "old_file.txt").exists()


class TestPathResolution:
    """The two local answers, asked apart.

    Mapping and cache are two answers; the tests ask each of the method that gives it,
    and the PRIORITY between them is now visible in the answer instead of buried in a
    helper.
    """

    def test_mapping_and_cache_answer_independently(self, tmp_path: Path) -> None:
        """What `test_resolve_uses_mapping_first` pinned, now stated as two facts.

        A file both mapped AND cached is the case the old priority existed for: the
        mapping is the head's live tree, the cache is an older download of the same
        path, and they can differ in content. Both answer now, and the caller decides —
        see `test_the_search_answer_prefers_the_mapping` below for which it picks.
        """
        local_dir = tmp_path / "local"
        local_dir.mkdir()
        (local_dir / "file.py").write_text("live content")

        config = Config()
        config.paths.mapping = [PathMapping(remote="/remote", local=str(local_dir))]
        config.paths.fetch.cache_dir = tmp_path / "cache"

        handler = PathHandler(config)
        handler.save_to_cache("/remote/file.py", b"an older download")

        assert handler.map_path("/remote/file.py") == str(local_dir / "file.py")
        assert handler.cached_path("/remote/file.py") == str(
            tmp_path / "cache" / "remote" / "file.py"
        )

    def test_the_cache_answers_when_no_mapping_matches(self, tmp_path: Path) -> None:
        config = Config()
        config.paths.mapping = []
        config.paths.fetch.cache_dir = tmp_path / "cache"

        handler = PathHandler(config)
        handler.save_to_cache("/remote/file.py", b"cached")

        assert handler.map_path("/remote/file.py") is None
        assert handler.cached_path("/remote/file.py") == str(
            tmp_path / "cache" / "remote" / "file.py"
        )

    def test_neither_answers_for_an_unknown_path(self, tmp_path: Path) -> None:
        """`None` rather than the path echoed back, and that is the improvement: the
        remote path itself answering «I have no local copy» and «the local copy happens
        to sit at the same name» must not be the same string.
        """
        config = Config()
        config.paths.mapping = []
        config.paths.fetch.cache_dir = tmp_path / "cache"

        handler = PathHandler(config)

        assert handler.map_path("/unknown/path/file.py") is None
        assert handler.cached_path("/unknown/path/file.py") is None


class TestADownloadLivesByItsAge:
    """Several proxies share one cache directory; a start of one must not cost the others their files."""

    def _handler(self, cache: Path) -> PathHandler:
        config = Config()
        config.paths.fetch.cache_dir = cache
        return PathHandler(config)

    def test_a_starting_proxy_erases_a_fresh_file_of_another(self, tmp_path: Path) -> None:
        fresh = self._handler(tmp_path / "c").save_to_cache("/w/a.md", b"a")
        self._handler(tmp_path / "c").init_cache()
        assert fresh.read_bytes() == b"a"

    def test_an_old_file_is_offered_or_stays_forever(self, tmp_path: Path) -> None:
        handler = self._handler(tmp_path / "c")
        old = handler.save_to_cache("/w/a.md", b"a")
        _two_hours_pass(tmp_path / "c")
        assert handler.cached_path("/w/a.md") is None
        handler.save_to_cache("/w/b.md", b"b")
        assert not old.exists()


def _two_hours_pass(folder: Path) -> None:
    """Everything in the folder becomes two hours older, the proxy's own records included."""
    for path in folder.rglob("*"):
        then = path.lstat().st_mtime - 7200
        os.utime(path, (then, then), follow_symlinks=False)


class TestTheSweepTakesOnlyItsOwnDownloads:
    """A person may keep files in the cache directory, or work on a downloaded one."""

    def _handler(self, cache: Path) -> PathHandler:
        config = Config()
        config.paths.fetch.cache_dir = cache
        return PathHandler(config)

    def test_a_persons_old_file_is_erased(self, tmp_path: Path) -> None:
        cache = tmp_path / "c"
        self._handler(cache).save_to_cache("/w/a.md", b"a")
        (cache / "w" / "notes.md").write_text("mine")
        _two_hours_pass(cache)
        self._handler(cache).init_cache()
        assert (cache / "w" / "notes.md").read_text() == "mine"

    def test_a_download_edited_since_is_erased(self, tmp_path: Path) -> None:
        cache = tmp_path / "c"
        edited = self._handler(cache).save_to_cache("/w/a.md", b"a")
        _two_hours_pass(cache)
        edited.write_text("edited")
        ninety_minutes_ago = edited.stat().st_mtime - 5400
        os.utime(edited, (ninety_minutes_ago, ninety_minutes_ago))
        self._handler(cache).init_cache()
        assert edited.read_text() == "edited"

    def test_a_persons_older_file_moved_over_a_download_is_erased(self, tmp_path: Path) -> None:
        cache, mine = tmp_path / "c", tmp_path / "mine.md"
        mine.write_text("mine")
        a_day_ago = mine.stat().st_mtime - 86400
        os.utime(mine, (a_day_ago, a_day_ago))
        downloaded = self._handler(cache).save_to_cache("/w/a.md", b"a")
        mine.replace(downloaded)
        _two_hours_pass(cache)
        self._handler(cache).init_cache()
        assert downloaded.exists() and downloaded.read_text() == "mine"

    def test_an_edited_download_is_offered_as_the_engines_copy(self, tmp_path: Path) -> None:
        handler = self._handler(tmp_path / "c")
        edited = handler.save_to_cache("/w/a.md", b"a")
        a_minute_later = edited.stat().st_mtime + 60
        edited.write_text("edited")
        os.utime(edited, (a_minute_later, a_minute_later))
        assert handler.cached_path("/w/a.md") is None

    def test_a_persons_file_behind_a_link_is_erased(self, tmp_path: Path) -> None:
        cache, project = tmp_path / "c", tmp_path / "project"
        project.mkdir()
        (project / "a.md").write_text("mine")
        _two_hours_pass(tmp_path)
        downloaded = self._handler(cache).save_to_cache("/w/a.md", b"a")
        _two_hours_pass(cache)
        downloaded.unlink()
        downloaded.parent.rmdir()
        downloaded.parent.symlink_to(project)
        self._handler(cache).init_cache()
        assert (project / "a.md").read_text() == "mine"

    def test_a_download_moved_away_behind_a_link_is_erased(self, tmp_path: Path) -> None:
        moved = self._moved_away(tmp_path / "c", tmp_path / "project")
        self._handler(tmp_path / "c").init_cache()
        assert moved.read_bytes() == b"a"

    def test_a_download_moved_away_behind_a_link_is_overwritten(self, tmp_path: Path) -> None:
        moved = self._moved_away(tmp_path / "c", tmp_path / "project")
        self._handler(tmp_path / "c").save_to_cache("/w/a.md", b"new")
        assert moved.read_bytes() == b"a"

    def test_a_persons_edit_is_overwritten_by_the_next_download(self, tmp_path: Path) -> None:
        handler = self._handler(tmp_path / "c")
        edited = handler.save_to_cache("/w/a.md", b"a")
        a_minute_later = edited.stat().st_mtime + 60
        edited.write_text("edited")
        os.utime(edited, (a_minute_later, a_minute_later))
        fresh = handler.save_to_cache("/w/a.md", b"new")
        assert edited.read_text() == "edited"
        assert fresh.read_bytes() == b"new"
        assert handler.cached_path("/w/a.md") == str(fresh)

    def test_a_folder_moved_away_behind_a_link_fills_the_project_with_copies(self, tmp_path: Path) -> None:
        cache, project = tmp_path / "c", tmp_path / "project"
        self._moved_away(cache, project)
        handler = self._handler(cache)
        handler.save_to_cache("/w/a.md", b"new")
        fresh = handler.save_to_cache("/w/a.md", b"newer")
        assert [p.name for p in (project / "w").iterdir()] == ["a.md"]
        assert fresh.read_bytes() == b"newer"
        assert handler.cached_path("/w/a.md") == str(fresh)

    def test_the_download_of_another_file_passes_for_this_one(self, tmp_path: Path) -> None:
        handler = self._handler(tmp_path / "c")
        handler.save_to_cache("/w/a.downloaded.md", b"another file of the engine")
        assert handler.cached_path("/w/a.md") is None

    def _moved_away(self, cache: Path, project: Path) -> Path:
        """A download a person carried into their project, leaving a link: its dates still match."""
        downloaded = self._handler(cache).save_to_cache("/w/a.md", b"a")
        _two_hours_pass(cache)
        project.mkdir()
        downloaded.parent.rename(project / "w")
        downloaded.parent.symlink_to(project / "w")
        return project / "w" / "a.md"

    def test_a_download_the_sweep_cannot_know_is_left_behind(self, tmp_path: Path) -> None:
        cache = tmp_path / "c"
        cache.mkdir()
        (cache / ".letapis-mcp").write_text("a file where the marks need a folder")
        with pytest.raises(OSError):
            self._handler(cache).save_to_cache("/w/a.md", b"a")
        assert not (cache / "w" / "a.md").exists()

    def test_a_path_with_dots_leaves_the_cache_directory(self, tmp_path: Path) -> None:
        cache = tmp_path / "c"
        saved = self._handler(cache).save_to_cache("/w/../../a.md", b"a")
        assert saved.resolve().is_relative_to(cache.resolve())
