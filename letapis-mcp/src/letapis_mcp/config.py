"""Configuration management for letapis MCP.

Supports:
- Environment variables (LETAPIS_SERVER_URL, LETAPIS_API_KEY, etc.)
- Config file (YAML)
- Default values
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class PathMapping:
    """Maps remote paths to local paths."""

    remote: str
    local: str


@dataclass
class FetchConfig:
    """Configuration for file fetching."""

    enabled: bool = False
    cache_dir: Path = field(default_factory=lambda: Path.home() / ".letapis_cache")
    clear_on_start: bool = False
    """Erase the whole directory at start. Other proxies on the machine may keep their files there."""
    max_age_seconds: float = 3600.0
    """A downloaded file older than this is removed: it is a working copy, not an archive."""


@dataclass
class ServerConfig:
    """Configuration for letapis-core server connection."""

    url: str = "http://localhost:3131"
    api_key: str | None = None
    timeout: int = 60
    engine_poll_seconds: float = 5.0
    """How often the proxy asks the engine again while the agent is shown the outage surface."""
    tools_ttl_seconds: float = 30.0
    """How long a loaded tool list may be served; after it the next call reloads it (0 = always expired)."""


@dataclass
class PathsConfig:
    """Configuration for path handling."""

    mapping: list[PathMapping] = field(default_factory=list)
    fetch: FetchConfig = field(default_factory=FetchConfig)


@dataclass
class LogConfig:
    """Where the proxy records engine failures.

    On unless switched off: the record is needed on the day of an unforeseen failure,
    and a log that has to be enabled beforehand is absent exactly then.
    """

    enabled: bool = True
    file: Path | None = None
    """None means the platform's place, `journal.default_path()`."""


RESERVED_ENGINE_NAMES = frozenset({"all"})
"""Words the `engine` parameter keeps for itself."""

_ENGINE_NAME = re.compile(r"[A-Za-z0-9_-]+")


def _positive(settings: dict[str, Any], key: str, default: float) -> float:
    value = settings.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value < float("inf"):
        raise ValueError(f"`{key}` must be a positive number of seconds, got {value!r}")
    return float(value)


@dataclass
class Config:
    """Main configuration for letapis MCP."""

    server: ServerConfig = field(default_factory=ServerConfig)
    paths: PathsConfig = field(default_factory=PathsConfig)
    log: LogConfig = field(default_factory=LogConfig)
    engines: dict[str, Config] = field(default_factory=dict)
    """Engines listed by name, each with `server` and `paths` of its own; empty when the file has one engine."""
    default_engine: str | None = None
    all_timeout_seconds: float = 25.0
    """How long `engine: all` waits for an engine before answering without it."""
    patience_seconds: float = 2.0
    """How long the start and a tool list wait for a silent engine; what comes later is announced."""

    @classmethod
    def load(cls, config_path: str | None = None) -> Config:
        """Load configuration from environment and config file.

        Args:
            config_path: Explicit path to config file (highest priority).

        Priority (highest to lowest):
        1. Explicit config_path argument
        2. LETAPIS_CONFIG environment variable
        3. Default locations
        4. Environment variable overrides (always applied)
        5. Default values
        """
        config = cls()

        path_to_load: Path | None = None

        if config_path:
            # Explicit argument has highest priority
            path_to_load = Path(config_path)
        elif env_path := os.environ.get("LETAPIS_CONFIG"):
            path_to_load = Path(env_path)
        else:
            # Check default locations
            default_paths = [
                Path.home() / ".config" / "letapis-mcp" / "config.yaml",
                Path.home() / ".config" / "letapis-mcp" / "config.yml",
                Path.cwd() / ".letapis-mcp.yaml",
                Path.cwd() / ".letapis-mcp.yml",
            ]
            for path in default_paths:
                if path.exists():
                    path_to_load = path
                    break

        if path_to_load and path_to_load.exists():
            config = cls._load_from_file(path_to_load)

        config = cls._apply_env_overrides(config)

        return config

    @classmethod
    def _load_from_file(cls, path: Path) -> Config:
        """Load configuration from YAML file."""
        with open(path) as f:
            data = yaml.safe_load(f) or {}

        return cls._from_dict(data)

    @classmethod
    def _from_dict(cls, data: dict[str, Any]) -> Config:
        """Create Config from dictionary."""
        config = cls()

        if "engines" in data:
            config.engines = cls._listed_engines(data)
            config.default_engine = data["default_engine"]
            config.all_timeout_seconds = _positive(
                data, "all_timeout_seconds", config.all_timeout_seconds
            )

        config.patience_seconds = _positive(data, "patience_seconds", config.patience_seconds)

        # Server config
        if "server" in data:
            server_data = data["server"]
            config.server.url = server_data.get("url", config.server.url)
            config.server.api_key = cls._expand_env(
                server_data.get("api_key", config.server.api_key)
            )
            config.server.timeout = server_data.get("timeout", config.server.timeout)
            config.server.tools_ttl_seconds = server_data.get(
                "tools_ttl_seconds", config.server.tools_ttl_seconds
            )

        # Paths config
        if "paths" in data:
            paths_data = data["paths"]

            # Path mapping
            if "mapping" in paths_data:
                config.paths.mapping = [
                    PathMapping(remote=m["remote"], local=m["local"])
                    for m in paths_data["mapping"]
                ]

            # Fetch config
            if "fetch" in paths_data:
                fetch_data = paths_data["fetch"]
                config.paths.fetch.enabled = fetch_data.get(
                    "enabled", config.paths.fetch.enabled
                )
                if "cache_dir" in fetch_data:
                    config.paths.fetch.cache_dir = Path(
                        os.path.expanduser(fetch_data["cache_dir"])
                    )
                config.paths.fetch.clear_on_start = fetch_data.get(
                    "clear_on_start", config.paths.fetch.clear_on_start
                )
                config.paths.fetch.max_age_seconds = _positive(
                    fetch_data, "max_age_seconds", config.paths.fetch.max_age_seconds
                )

        if "log" in data:
            log_data = data["log"] or {}
            config.log.enabled = bool(log_data.get("enabled", config.log.enabled))
            if log_data.get("file"):
                config.log.file = Path(os.path.expanduser(log_data["file"]))

        return config

    @classmethod
    def _listed_engines(cls, data: dict[str, Any]) -> dict[str, Config]:
        """The `engines` section, or ValueError saying what keeps a call from finding its engine."""
        listed = data["engines"]
        if not isinstance(listed, dict) or not listed:
            raise ValueError("`engines` must list at least one engine by name")
        if beside := {"server", "paths"} & set(data):
            raise ValueError(
                f"{', '.join(sorted(beside))} beside `engines`: move it under the engine it belongs to"
            )
        for name in listed:
            if not _ENGINE_NAME.fullmatch(str(name)) or name in RESERVED_ENGINE_NAMES:
                raise ValueError(
                    f"{name!r} cannot name an engine: use letters, digits, '_' and '-', and not "
                    f"{', '.join(sorted(RESERVED_ENGINE_NAMES))}"
                )
        if (default := data.get("default_engine")) not in listed:
            raise ValueError(
                f"`default_engine` must name one of: {', '.join(map(str, listed))}; got {default!r}"
            )
        engines = {}
        for name, settings in listed.items():
            if not isinstance(settings, dict) or not (settings.get("server") or {}).get("url"):
                raise ValueError(f"engine {name!r} has no `server.url`")
            engines[str(name)] = cls._from_dict(
                {k: v for k, v in settings.items() if k in ("server", "paths")}
            )
            if len(listed) > 1:
                # The same path means different files on two engines.
                engines[str(name)].paths.fetch.cache_dir /= str(name)
        return engines

    @classmethod
    def _apply_env_overrides(cls, config: Config) -> Config:
        """Apply environment variable overrides.

        The variables of one engine — address, key, timeout, cache — cannot say which listed
        engine they mean, so with `engines` they are left out.
        """
        cls._apply_poll_period(config)
        if config.engines:
            return config

        if url := os.environ.get("LETAPIS_SERVER_URL"):
            config.server.url = url

        if api_key := os.environ.get("LETAPIS_API_KEY"):
            config.server.api_key = api_key

        if timeout := os.environ.get("LETAPIS_TIMEOUT"):
            config.server.timeout = int(timeout)

        if cache_dir := os.environ.get("LETAPIS_CACHE_DIR"):
            config.paths.fetch.cache_dir = Path(os.path.expanduser(cache_dir))

        if os.environ.get("LETAPIS_FETCH_ENABLED", "").lower() in ("true", "1", "yes"):
            config.paths.fetch.enabled = True

        return config

    @staticmethod
    def _apply_poll_period(config: Config) -> None:
        if poll := os.environ.get("LETAPIS_ENGINE_POLL_SECONDS"):
            try:
                period = float(poll)
            except ValueError:
                period = 0.0
            if not (0 < period < float("inf")):
                raise ValueError(
                    f"LETAPIS_ENGINE_POLL_SECONDS must be a positive finite number, got {poll!r}"
                )
            config.server.engine_poll_seconds = period

    @staticmethod
    def _expand_env(value: str | None) -> str | None:
        """Expand ${VAR} patterns in string values."""
        if value is None:
            return None

        if value.startswith("${") and value.endswith("}"):
            env_var = value[2:-1]
            return os.environ.get(env_var)

        return value
