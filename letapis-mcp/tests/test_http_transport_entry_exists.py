"""The bridge can be started as a network service: --transport http --port, answering a
plain GET health probe the way the panel's service card checks a service.

The names these probes call (parse_args, build_http_app) do not exist on the stdio-only
bridge: that absence is the red.
"""
from __future__ import annotations

import letapis_mcp.server as srv


def test_parse_args_accepts_transport_and_port():
    args = srv.parse_args(["--transport", "http", "--port", "13131"])
    assert (args.transport, args.port) == ("http", 13131)


def test_default_transport_stays_stdio():
    args = srv.parse_args([])
    assert args.transport == "stdio"


def test_http_without_port_is_refused():
    import pytest

    with pytest.raises(SystemExit):
        srv.parse_args(["--transport", "http"])


def test_health_route_answers_a_plain_get():
    from starlette.testclient import TestClient

    client = TestClient(srv.build_http_app(), base_url="http://127.0.0.1")
    answer = client.get("/health")
    assert answer.status_code == 200, answer.text
    assert answer.json()["status"] == "ok"


def test_programmatic_http_without_port_is_refused_by_name(tmp_path):
    """The CLI refuses it at the parser; a programmatic caller must meet the same refusal —
    by the name of the argument — instead of starting a client, a cache and a poller and
    then serving on whatever port uvicorn makes of `None`. Bounded in time on purpose: the
    unfixed code does not raise, it hangs, and a hanging probe is no evidence. The engine
    address is a port nothing listens on, so the red never knocks on a real letapis-core."""
    import asyncio
    import threading

    config = tmp_path / "config.yaml"
    config.write_text(
        "server:\n"
        "  url: http://127.0.0.1:1\n"
        "  timeout: 0.5\n"
        "paths:\n"
        "  fetch:\n"
        f"    cache_dir: {tmp_path / 'cache'}\n"
        "log:\n"
        "  enabled: false\n"
    )

    outcome: dict = {}

    def call() -> None:
        try:
            asyncio.run(srv._async_main(config_path=str(config), transport="http"))
            outcome["result"] = "returned without a word"
        except BaseException as e:  # the refusal, whatever class it carries
            outcome["result"] = e

    worker = threading.Thread(target=call, daemon=True)
    worker.start()
    worker.join(10)
    assert not worker.is_alive(), "no refusal within 10s — the call went on to serve"
    result = outcome.get("result")
    assert isinstance(result, ValueError) and "--transport http requires" in str(result), result