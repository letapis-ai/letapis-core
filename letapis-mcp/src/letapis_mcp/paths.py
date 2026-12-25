"""Path handling utilities for letapis MCP.

Handles:
- Path mapping (remote -> local)
- File fetching and caching
"""

from __future__ import annotations

import ntpath
import os
import posixpath
import shutil
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType

from letapis_mcp.config import Config

MARKS = ".letapis-mcp"
"""Directory inside the cache: an empty file per download, at the download's own path and with its date."""


ASIDE = ".letapis-aside"
"""Directory inside the cache for downloads whose own place is not theirs to take."""

ASIDE_PLACES = 100
"""How many places aside are tried: a link or a person's file may refuse every one of them."""


class PathHandler:
    """Handles path mapping and file fetching."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self._cache_initialized = False

    def init_cache(self) -> None:
        """Create the cache directory and remove what is past its age.

        Other proxies on the machine may use the same directory, so a start leaves fresh
        files alone; only `clear_on_start`, asked for in the settings, erases everything.
        """
        if self._cache_initialized:
            return

        cache_dir = self.config.paths.fetch.cache_dir

        if self.config.paths.fetch.clear_on_start and cache_dir.exists():
            shutil.rmtree(cache_dir)

        cache_dir.mkdir(parents=True, exist_ok=True)
        self._cache_initialized = True
        self.sweep()

    def sweep(self) -> None:
        """Remove this proxy's downloads past their age; whatever has no mark is not ours."""
        root = self.config.paths.fetch.cache_dir
        marks = root / MARKS
        if marks.is_symlink():
            return
        for folder, _, names in os.walk(marks, topdown=False):
            for mark in (Path(folder, name) for name in names):
                if not self._expired(mark):
                    continue
                file = root / mark.relative_to(marks)
                if _reached_without_links(file, root) and _same_date(file, mark):
                    _remove(file, root)
                _remove(mark, marks)

    def _expired(self, path: Path) -> bool:
        try:
            written = path.lstat().st_mtime
        except OSError:
            return False  # another proxy removed it first
        return time.time() - written > self.config.paths.fetch.max_age_seconds

    def map_path(self, remote_path: str) -> str | None:
        """Map remote path to local path using configured mappings.

        Args:
            remote_path: Path as returned by letapis-core

        Returns:
            Local path if mapping exists, None otherwise
        """
        for mapping in self.config.paths.mapping:
            if remote_path.startswith(mapping.remote):
                local = Path(mapping.local) / below(remote_path, mapping.remote)
                if local.exists():
                    return str(local)
        return None

    def get_cache_path(self, remote_path: str) -> Path:
        """Get cache path for a remote file.

        Args:
            remote_path: Remote file path

        Returns:
            Path where file would be cached
        """
        self.init_cache()
        relative = below(remote_path)
        # An engine path must not land among the marks or the downloads laid aside.
        if relative.split(os.sep, 1)[0] in (MARKS, ASIDE):
            relative = "_" + relative
        return self.config.paths.fetch.cache_dir / relative

    def save_to_cache(self, remote_path: str, content: bytes) -> Path:
        """Save file content to cache, with the mark that lets the sweep remove it later.

        The mark comes second: put first, it would point at a person's file whenever the
        write itself failed, and the sweep would erase that file.

        Args:
            remote_path: Remote file path
            content: File content

        Returns:
            Local cache path: one under `ASIDE` when the usual place is not ours to write
        """
        primary = self.get_cache_path(remote_path)
        self.sweep()
        root = self.config.paths.fetch.cache_dir
        cache_path = next(
            (path for path in self._places(primary)
             if _reached_without_links(path, root)
             and (not os.path.lexists(path) or _same_date(path, self._mark(path)))),
            None,
        )
        if cache_path is None:
            raise _no_place(primary, root)
        _in_its_directory(cache_path, lambda: _write_whole(cache_path, content))
        mark = self._mark(cache_path)
        try:
            _in_its_directory(mark, lambda: _date_as(mark, cache_path))
        except OSError:
            if _reached_without_links(cache_path, root):
                _remove(cache_path, root)
            raise
        return cache_path

    def cached_path(self, remote_path: str) -> str | None:
        """This file's earlier DOWNLOAD, if the proxy holds one — never a mapping.

        The two local answers are different facts and license different conclusions:

        * a mapping says the head already holds this tree on its own disk — it could
          open the file with no proxy at all, and the engine has no say in that;
        * a cache hit says the proxy downloaded the file at some earlier moment, under a
          permission asked THEN. It is a snapshot, and it may be stale. A file edited since,
          or put there by a person, is not one.

        They are answered separately so every answer says which fact it is: fused into
        one string, a stale download would read as a permission the head never asked for.
        """
        primary = self.get_cache_path(remote_path)
        root = self.config.paths.fetch.cache_dir
        for path in self._places(primary):
            mark = self._mark(path)
            if (_reached_without_links(path, root) and _same_date(path, mark)
                    and not self._expired(mark)):
                return str(path)
            if path != primary and not os.path.lexists(path):
                return None
        return None

    def _places(self, primary: Path) -> Iterator[Path]:
        """Where a download of `primary` may lie: its own place, then numbered places aside."""
        yield primary
        root = self.config.paths.fetch.cache_dir
        relative = primary.relative_to(root)
        for number in range(1, ASIDE_PLACES + 1):
            yield root / ASIDE / str(number) / relative

    def _mark(self, cache_path: Path) -> Path:
        root = self.config.paths.fetch.cache_dir
        return root / MARKS / cache_path.relative_to(root)


def below(remote_path: str, folder: str = "", local: ModuleType = os.path) -> str:
    """The engine's path under its `folder`, as a relative path on this machine.

    The engine may run on another system, so the path is read by the rules of its own kind.
    On Windows those are always the Windows ones: a backslash separates there whoever wrote it.
    `local` is this machine's kind; only probes pass it.
    """
    foreign = not remote_path.startswith("/") and ntpath.splitdrive(remote_path)[0]
    windows = local is ntpath or foreign
    kind, separators = (ntpath, "\\/") if windows else (posixpath, "/")
    rest = remote_path[len(folder) :].lstrip(separators)
    # Collapsed first: a `..` would lead the file, or its mark, out of its directory.
    rest = kind.normpath(kind.sep + rest).lstrip(separators)
    # The drive stays as a name: without it C:\a.md would pass for a download of D:\a.md.
    return rest.replace(":", "_").replace("\\", local.sep) if windows else rest


def _in_its_directory(path: Path, write: Callable[[], object]) -> None:
    """Write with the directory in place.

    Another proxy's sweep may remove the directory in between, and the system names that
    differently each time, so any failure is tried again before it is believed.
    """
    for last in (False, False, True):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            write()
            return
        except OSError:
            if last:
                raise


def _no_place(primary: Path, root: Path) -> OSError:
    """The refusal when neither the file's own place nor any aside may be written."""
    first = root / ASIDE / "1" / primary.relative_to(root)
    under = first.relative_to(root).parts
    links = (root.joinpath(*under[: depth + 1]) for depth in range(len(under)))
    link = next((path for path in links if path.is_symlink()), None)
    remove = f"the link {link}" if link else f"your files under {root / ASIDE}"
    return OSError(
        f"{primary} is not this proxy's download, and no place under {root / ASIDE} may be "
        f"written either; remove {remove}"
    )


def _write_whole(path: Path, content: bytes) -> None:
    """The whole content at `path` or nothing new there: a write that fails leaves no stump."""
    part = path.with_name(f".letapis-part-{os.getpid()}")
    try:
        part.write_bytes(content)
        os.replace(part, path)
    finally:
        part.unlink(missing_ok=True)


def _reached_without_links(file: Path, root: Path) -> bool:
    """Past a link lies a tree of someone else's, with a file of its own under this name."""
    return os.path.realpath(file) == os.path.join(os.path.realpath(root), file.relative_to(root))


def _date_as(mark: Path, file: Path) -> None:
    """Put the mark there with the file's own date, which is how the file is known later."""
    date = file.lstat().st_mtime_ns
    mark.touch()
    os.utime(mark, ns=(date, date))


def _same_date(file: Path, mark: Path) -> bool:
    """Whether the file is the one downloaded: an edit or a file put over it brings another date.

    Not «no newer than»: a person's file moved here keeps its date and may be older.
    """
    try:
        return file.lstat().st_mtime_ns == mark.lstat().st_mtime_ns
    except OSError:
        return False  # another proxy took one of them; unable to compare, keep the file


def _remove(path: Path, root: Path) -> None:
    """Remove a file and the directories it leaves empty, up to `root`."""
    try:
        path.unlink()
        for folder in path.parents:
            if folder == root:
                return
            folder.rmdir()
    except OSError:
        pass  # another proxy removed it first, or the directory still holds something
