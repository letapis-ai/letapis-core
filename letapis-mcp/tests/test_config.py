"""Tests for configuration loading."""

from __future__ import annotations

import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import pytest

from letapis_mcp.config import Config, PathMapping


class TestConfigDefaults:
    """Test default configuration values."""

    def test_default_server_url(self) -> None:
        """Default server URL should be localhost:3131."""
        config = Config()
        assert config.server.url == "http://localhost:3131"

    def test_default_timeout(self) -> None:
        """Default timeout should be 60 seconds."""
        config = Config()
        assert config.server.timeout == 60

    def test_default_api_key_is_none(self) -> None:
        """API key should be None by default."""
        config = Config()
        assert config.server.api_key is None

    def test_default_fetch_disabled(self) -> None:
        """Fetch should be disabled by default."""
        config = Config()
        assert config.paths.fetch.enabled is False

    def test_default_cache_dir(self) -> None:
        """Default cache dir should be ~/.letapis_cache."""
        config = Config()
        assert config.paths.fetch.cache_dir == Path.home() / ".letapis_cache"


class TestConfigEnvOverrides:
    """Test environment variable overrides."""

    def test_server_url_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """LETAPIS_SERVER_URL should override default."""
        monkeypatch.setenv("LETAPIS_SERVER_URL", "http://example.com:9000")
        config = Config.load()
        assert config.server.url == "http://example.com:9000"

    def test_api_key_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """LETAPIS_API_KEY should set api_key."""
        monkeypatch.setenv("LETAPIS_API_KEY", "test-key-123")
        config = Config.load()
        assert config.server.api_key == "test-key-123"

    def test_timeout_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """LETAPIS_TIMEOUT should override default."""
        monkeypatch.setenv("LETAPIS_TIMEOUT", "120")
        config = Config.load()
        assert config.server.timeout == 120

    def test_fetch_enabled_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """LETAPIS_FETCH_ENABLED should enable fetch."""
        monkeypatch.setenv("LETAPIS_FETCH_ENABLED", "true")
        config = Config.load()
        assert config.paths.fetch.enabled is True

    def test_cache_dir_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """LETAPIS_CACHE_DIR should override default."""
        monkeypatch.setenv("LETAPIS_CACHE_DIR", "/tmp/letapis-test-cache")
        config = Config.load()
        assert config.paths.fetch.cache_dir == Path("/tmp/letapis-test-cache")


class TestConfigYamlLoading:
    """Test YAML configuration file loading."""

    def test_load_from_yaml(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Load config from YAML file."""
        yaml_content = """
server:
  url: http://test-server:8000
  api_key: yaml-api-key
  timeout: 90

paths:
  mapping:
    - remote: /remote/path
      local: /local/path
  fetch:
    enabled: true
    cache_dir: /tmp/yaml-cache
    clear_on_start: false
"""
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml_content)
        monkeypatch.setenv("LETAPIS_CONFIG", str(config_file))

        config = Config.load()

        assert config.server.url == "http://test-server:8000"
        assert config.server.api_key == "yaml-api-key"
        assert config.server.timeout == 90
        assert len(config.paths.mapping) == 1
        assert config.paths.mapping[0].remote == "/remote/path"
        assert config.paths.mapping[0].local == "/local/path"
        assert config.paths.fetch.enabled is True
        assert config.paths.fetch.cache_dir == Path("/tmp/yaml-cache")
        assert config.paths.fetch.clear_on_start is False

    def test_env_overrides_yaml(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Environment variables should override YAML values."""
        yaml_content = """
server:
  url: http://yaml-server:8000
  api_key: yaml-key
"""
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml_content)
        monkeypatch.setenv("LETAPIS_CONFIG", str(config_file))
        monkeypatch.setenv("LETAPIS_SERVER_URL", "http://env-server:9000")

        config = Config.load()

        # Env var should win
        assert config.server.url == "http://env-server:9000"
        # YAML should still apply for non-overridden values
        assert config.server.api_key == "yaml-key"


class TestConfigEnvExpansion:
    """Test ${VAR} expansion in YAML values."""

    def test_expand_env_in_api_key(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """${VAR} pattern in YAML should expand to env value."""
        yaml_content = """
server:
  url: http://test:8000
  api_key: ${TEST_API_KEY}
"""
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml_content)
        monkeypatch.setenv("LETAPIS_CONFIG", str(config_file))
        monkeypatch.setenv("TEST_API_KEY", "expanded-key-value")

        config = Config.load()

        assert config.server.api_key == "expanded-key-value"

    def test_expand_env_missing_returns_none(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """${VAR} with missing env var should return None."""
        yaml_content = """
server:
  api_key: ${NONEXISTENT_VAR}
"""
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml_content)
        monkeypatch.setenv("LETAPIS_CONFIG", str(config_file))
        # Don't set NONEXISTENT_VAR

        config = Config.load()

        assert config.server.api_key is None


class TestFailureLog:
    """Where the proxy records engine failures."""

    def test_the_log_is_on_by_default_at_the_platform_place(self) -> None:
        config = Config()
        assert config.log.enabled is True
        assert config.log.file is None

    def test_a_file_named_in_the_config_is_the_log(self) -> None:
        config = Config._from_dict({"log": {"file": "~/x/proxy.log"}})
        assert config.log.enabled is True
        assert config.log.file == Path.home() / "x" / "proxy.log"

    def test_the_log_can_be_switched_off(self) -> None:
        config = Config._from_dict({"log": {"enabled": False}})
        assert config.log.enabled is False


class TestEnginePollPeriod:
    """The period the proxy asks a down engine again: a positive finite number of seconds."""

    def test_the_default_is_five_seconds(self) -> None:
        assert Config().server.engine_poll_seconds == 5.0

    def test_a_positive_number_is_taken(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("LETAPIS_ENGINE_POLL_SECONDS", "0.25")
        assert Config._apply_env_overrides(Config()).server.engine_poll_seconds == 0.25

    @pytest.mark.parametrize("bad", ["0", "-1", "-0.5", "nan", "inf", "soon"])
    def test_a_period_that_cannot_be_one_is_refused(
        self, monkeypatch: pytest.MonkeyPatch, bad: str
    ) -> None:
        monkeypatch.setenv("LETAPIS_ENGINE_POLL_SECONDS", bad)
        with pytest.raises(ValueError, match="LETAPIS_ENGINE_POLL_SECONDS"):
            Config._apply_env_overrides(Config())


class TestSeveralEngines:
    """One settings file lists several engines, each with an address, a key and paths of its own."""

    LISTED = {
        "default_engine": "local",
        "engines": {
            "local": {"server": {"url": "http://here:1"}},
            "global": {
                "server": {"url": "http://there:2", "api_key": "k"},
                "paths": {"mapping": [{"remote": "/w", "local": "/x"}]},
            },
        },
    }

    def test_a_listed_engine_loses_its_own_address_key_or_mapping(self) -> None:
        config = Config._from_dict(self.LISTED)
        assert config.default_engine == "local"
        assert config.engines["local"].server.url == "http://here:1"
        assert config.engines["local"].server.api_key is None
        assert config.engines["local"].paths.mapping == []
        assert config.engines["global"].server.url == "http://there:2"
        assert config.engines["global"].server.api_key == "k"
        assert config.engines["global"].paths.mapping == [PathMapping("/w", "/x")]

    def test_an_address_in_the_environment_replaces_a_listed_engine(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("LETAPIS_SERVER_URL", "http://stray:9")
        monkeypatch.setenv("LETAPIS_API_KEY", "stray")
        config = Config._apply_env_overrides(Config._from_dict(self.LISTED))
        assert [e.server.url for e in config.engines.values()] == ["http://here:1", "http://there:2"]
        assert config.engines["local"].server.api_key is None

    @pytest.mark.parametrize(
        ("change", "named"),
        [
            ({"default_engine": None}, "default_engine"),
            ({"default_engine": "nas"}, "nas"),
            ({"default_engine": "all", "engines": {"all": {}, "local": {}}}, "all"),
            ({"default_engine": "a:b", "engines": {"a:b": {}, "local": {}}}, "a:b"),
            ({"server": {"url": "http://third:3"}}, "server"),
            ({"engines": {"local": {"server": {"url": "http://here:1"}}, "nas": {}}}, "nas"),
        ],
        ids=["no-default", "default-not-listed", "reserved-name", "colon-in-name", "both-forms", "no-address"],
    )
    def test_a_list_that_names_no_clear_engine_starts_the_proxy(self, change, named) -> None:
        with pytest.raises(ValueError, match=named):
            Config._from_dict({**self.LISTED, **change})

    def test_two_engines_share_one_cache_directory(self) -> None:
        shared = {"server": {"url": "http://x:1"}, "paths": {"fetch": {"cache_dir": "/c"}}}
        both = Config._from_dict({"default_engine": "a", "engines": {"a": shared, "b": shared}})
        assert [e.paths.fetch.cache_dir for e in both.engines.values()] == [Path("/c/a"), Path("/c/b")]
        alone = Config._from_dict({"default_engine": "a", "engines": {"a": shared}})
        assert alone.engines["a"].paths.fetch.cache_dir == Path("/c")
