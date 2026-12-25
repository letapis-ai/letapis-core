"""One bridge process, many heads over streamable HTTP: each sees its own list, a change
reaches every connected head once, and a kill mid-service brings the full set back.

The proxy is a real process on `--transport http`; the engine is the loopback double.
Nothing in the proxy is replaced.
"""
from __future__ import annotations

import asyncio
import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from mcp import ClientSession, types
from mcp.client.streamable_http import streamable_http_client

from tests.e2e.engine_double import (
    REGISTRY,
    TOOLS,
    EngineDouble,
    Reply,
    call,
    healthy,
    write_config,
)

pytestmark = pytest.mark.asyncio

FULL_NAMES = {t["name"] for t in REGISTRY["tools"]} | {"fetch_file"}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Bridge:
    """The real proxy started as a network service, killed and restarted by hand."""

    def __init__(self, config: Path, env: dict[str, str] | None = None) -> None:
        self.config = config
        self.env = env or {}
        self.port = free_port()
        self._proc: subprocess.Popen | None = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> None:
        errlog = open(self.config.parent / "bridge.stderr", "w")
        self._proc = subprocess.Popen(
            [
                sys.executable, "-m", "letapis_mcp",
                "--config", str(self.config),
                "--transport", "http", "--port", str(self.port),
            ],
            cwd=str(self.config.parent),
            env={**os.environ, **self.env},
            stderr=errlog,
            stdout=subprocess.DEVNULL,
        )

    def kill(self) -> None:
        assert self._proc is not None
        os.kill(self._proc.pid, signal.SIGKILL)
        self._proc.wait(timeout=10)
        self._proc = None

    def health(self, timeout: float = 30.0) -> bool:
        """True once GET /health answers 200 — the panel's own probe of liveness."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen(f"{self.url}/health", timeout=1) as r:
                    if r.status == 200:
                        return True
            except OSError:
                pass
            time.sleep(0.2)
        return False


class Head:
    """What one host hears unasked: the list-changed notifications, counted."""

    def __init__(self) -> None:
        self.list_changed = 0
        self.told = asyncio.Event()

    async def __call__(self, message) -> None:
        if isinstance(getattr(message, "root", message), types.ToolListChangedNotification):
            self.list_changed += 1
            self.told.set()


@asynccontextmanager
async def head(url: str, counter: Head):
    async with streamable_http_client(f"{url}/mcp") as (read, write):
        async with ClientSession(read, write, message_handler=counter) as session:
            session.initialize_answer = await session.initialize()
            yield session


def serving(state: dict):
    """The engine lists `state["engine"]["tools"]`; a call answers what the engine answers."""

    def script(request):
        if request.path == TOOLS:
            return Reply.json(200, state["engine"])
        return healthy(request)

    return script


async def test_two_heads_over_http_are_told_and_a_restart_brings_the_full_set_back(tmp_path):
    # The engine starts listing one name short, the way the stdio announcement probes hold
    # it: a call for the missing name is what makes the proxy load the changed list, and
    # the heads' shown surface is then unlike it — the change every head must hear.
    without_search = {"tools": [t for t in REGISTRY["tools"] if t["name"] != "search"]}
    state = {"engine": without_search}
    double = EngineDouble(serving(state))
    double.start()
    bridge = Bridge(write_config(tmp_path, double.url))
    bridge.start()
    try:
        assert bridge.health(), "the bridge never answered GET /health"

        a, b = Head(), Head()
        async with head(bridge.url, a) as sa, head(bridge.url, b) as sb:
            # What the handshake answers is what the stdio branch advertises: list
            # changes are deliverable, on either protocol era.
            caps = sa.initialize_answer.model_dump(by_alias=True).get("capabilities", {})
            assert caps.get("tools", {}).get("listChanged") is True, caps

            names_a = {t.name for t in (await sa.list_tools()).tools}
            names_b = {t.name for t in (await sb.list_tools()).tools}
            assert FULL_NAMES - {"search"} <= names_a, names_a
            assert FULL_NAMES - {"search"} <= names_b, names_b

            # The engine starts listing `search`: every connected head hears it, each once.
            state["engine"] = {"tools": REGISTRY["tools"]}
            await call(sa, "search", {"query": "x"})
            await sa.send_ping()
            await sb.send_ping()
            assert (a.list_changed, b.list_changed) == (1, 1), (a.list_changed, b.list_changed)
            assert FULL_NAMES <= {t.name for t in (await sa.list_tools()).tools}

            # The kill lands while `sa` is still an open session.
            bridge.kill()

        assert not bridge.health(timeout=5), "the killed bridge still answers /health"

        # The service comes back on the same port; a head that arrives whole gets the
        # full set — the listing the dead session never finished is answered in full.
        bridge.start()
        assert bridge.health(), "the restarted bridge never answered GET /health"
        c = Head()
        async with head(bridge.url, c) as sc:
            shown = {t.name for t in (await sc.list_tools()).tools}
        assert FULL_NAMES <= shown, shown
    finally:
        if bridge._proc is not None:
            bridge.kill()
        double.stop()