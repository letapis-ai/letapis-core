"""letapis MCP Server.

MCP server that proxies requests to letapis-core REST API.
Uses low-level Server API for dynamic tool registration.
"""

from __future__ import annotations

import asyncio
import json
import sys
from collections.abc import Awaitable, Callable
from typing import Any

import mcp.server.stdio
from mcp import types
from mcp.server import ServerRequestContext
from mcp.server.lowlevel import NotificationOptions, Server
from mcp.server.models import InitializationOptions
from mcp.server.streamable_http import MCP_SESSION_ID_HEADER
from mcp.server.subscriptions import InMemorySubscriptionBus, ListenHandler
from mcp.shared.subscriptions import ToolsListChanged

from letapis_mcp import journal, tasks
from letapis_mcp.answers import (
    describe,
    engine_failure,
    log_fields,
    outcome_of,
    refused_advice,
)
from letapis_mcp.client import ToolList, letapisClient
from letapis_mcp.config import Config
from letapis_mcp.engines import PARAMETER, Engine, Engines, one_engine_only, undeclared, within
from letapis_mcp.paths import PathHandler

# Global state (initialized on startup)
_engines: Engines | None = None


class _HostView:
    """One connected head's share of the session state: where its notifications ride, and the
    surface it was last given or told about — a surface unlike it is announced to THAT head."""

    __slots__ = ("session", "shown")

    def __init__(self) -> None:
        self.session: Any = None
        self.shown: list[types.Tool] | None = None


_hosts: dict[str, _HostView] = {}
"""Per-connection views, keyed by the `mcp-session-id` header the transport stamped on the
request — «local» where none carries one: stdio (one head per process) and every head of the
2026-07-28 wire over HTTP, which have no session and share that view. One bridge process
serves many heads, so what each was shown is a fact about that head, not about the process.
A view lives as long as its session does — no patience of silence ends it early."""


_held: list[list[types.Tool]] = []
"""The surfaces heads without a session may hold: the last one announced to the listen
streams, and every one listed since. One of them unlike the engine's means news."""


_following: dict[str, asyncio.Task] = {}
"""The reload of an expired list running behind the answers, at most one per engine."""


# The key a client reads to keep one tool's description loaded while the rest of the
# server's surface is deferred. Set per tool, it works independently of the
# server-level `alwaysLoad` in the client's MCP config.
ALWAYS_LOAD_META: dict[str, Any] = {"anthropic/alwaysLoad": True}


#: Over stdio the introduction is taken once, at the start; a host gives the connection 30 s.
STDIO_INTRODUCTION_SECONDS = 20.0

#: Tools whose descriptions stay in the caller's window from the first second.
#:
#: The rest of the surface is deferred: the caller sees the names and fetches a
#: description when it decides to call one. Pinning a name costs its description in
#: every session that mounts this proxy, so the list is short by design. The two
#: search tools are here because a session reaches for them constantly; recall is
#: here because a caller cannot ask whether something was decided before until it
#: knows the question is askable, and the description is where it learns that.
#:
#: One name from the memory group, not the group. The engine serves eight `ena_`
#: tools; the other seven write, correct, forget, audit, or read memory along one
#: narrow axis, and a caller reaches for those knowing already what it wants.
ALWAYS_LOADED: tuple[str, ...] = ("search", "blast_radius", "ena_get_context")


# Local tool definition for fetch_file (handled by letapis-mcp, not letapis-core)
FETCH_FILE_TOOL = types.Tool(
    name="fetch_file",
    description="""Fetch file from letapis-core and cache locally.

Use when Read tool fails on a path from search results. The engine has a list of names of keys and
password files, such as `.env` or `id_rsa`. It refuses those, and links that lead to them: that is
not a fault of the call.

Args:
    path: Remote file path
    reveal: Hidden folders this call may read from (see the field description)

Returns:
    Local path to cached file
""",
    inputSchema={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Remote file path"},
            # Declared HERE and nowhere else: this tool is the proxy's own,
            # not one of the engine's, so it does not inherit the engine's schema the
            # way the other seven surfaces do. A parameter missing from this dict does
            # not exist for the head that calls the tool.
            "reveal": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Hidden folders THIS call may read from, by absolute path. A folder marked hidden in the engine is indexed like any other and answers nobody who did not name it here, so a copy of a tree made for one piece of work stays out of everyone else's results. Omit it and you read the originals, never a copy; a path inside a hidden folder you did not name is refused exactly as an unindexed path is. `list_folders` marks which folders are hidden.",
            },
        },
        "required": ["path"],
    },
)


def get_engines() -> Engines:
    """The engines this proxy serves."""
    if _engines is None:
        raise RuntimeError("Engines not initialized")
    return _engines


def _url() -> str:
    return _engines.url if _engines else "unknown"


def _host_key(ctx: ServerRequestContext) -> str:
    """Which head a request belongs to: the session id SHTTP stamped on it, «local» otherwise.

    Read off the public request rather than the session's private `_connection`, so the key
    survives however the SDK renames its internals. «local» belongs to stdio, the unit doubles
    and every HTTP head of the 2026-07-28 wire; for the last `_held` says what to announce.
    """
    request = getattr(ctx, "request", None)
    headers = getattr(request, "headers", None)
    session_id = headers.get(MCP_SESSION_ID_HEADER) if headers else None
    return session_id or "local"


def _keep_view(ctx: ServerRequestContext) -> _HostView:
    view = _hosts.setdefault(_host_key(ctx), _HostView())
    view.session = ctx.session
    return view


class _SessionLedger:
    """The session ids one server's transport still routes; it says once that it cannot read them.

    Membership IS the lifetime of the session: the manager pops an id the moment it starts
    answering 404 (`_discard_session`), so a view outlives exactly its session — and a head
    merely quiet, stream still open, is never judged gone by a clock. The registry is the
    SDK's private face (`Server.session_manager` is public, enumerating live sessions is
    not); when it cannot be read the answer is None, which keeps every view: losing a
    notification for a head that is alive is worse than keeping a ghost whose writes the
    SDK drops silently. Fail-open speaks once where it is an anomaly: a manager that exists
    but no longer carries the ledger is an SDK shape change. A mode with no manager at all
    (stdio, the pre-serve window) has no registry by design — there the silence is the
    guarantee itself: a healthy session writes nothing.
    """

    def __init__(self, server: Any) -> None:
        self.server = server
        self.noted = False

    def live_ids(self) -> frozenset[str] | None:
        try:
            return frozenset(self.server.session_manager._server_instances)
        except AttributeError as e:
            if not self.noted:
                self.noted = True
                journal.record(
                    _url(), "session ledger unreadable",
                    f"kind=fail-open error={type(e).__name__} keeping-all-views",
                )
            return None
        except RuntimeError:
            return None


def _prune_ended(hosts: dict[str, _HostView], live: frozenset[str] | None) -> None:
    """Drop views whose session the transport has stopped routing; None keeps every view."""
    if live is None:
        return
    # «local» is the stdio and unit-double fallback key, never a transport session.
    for key in [k for k in hosts if k not in live and k != "local"]:
        del hosts[key]


async def list_tools(
    ctx: ServerRequestContext, params: types.PaginatedRequestParams | None
) -> types.ListToolsResult:
    """List available tools, from the same tool list the calls are routed by."""
    view = _keep_view(ctx)
    view.shown = await tool_surface(get_engines(), _url())
    if _host_key(ctx) == "local" and view.shown not in _held:
        _held.append(view.shown)
    return types.ListToolsResult(tools=view.shown)


def surface_of(tools: tuple[dict[str, Any], ...]) -> list[types.Tool]:
    """The tools the agent is shown for the engine's definitions `tools`."""
    surface = [
        types.Tool(
            name=t["name"],
            description=t.get("description", ""),
            inputSchema=t.get("inputSchema", {"type": "object"}),
            # Passed through rather than derived here: destructiveness is the
            # engine's statement about its own tool, and a second opinion in
            # the proxy is one more place to drift. Absent upstream stays
            # absent — `None` keeps the field off the wire entirely, so a
            # client reading the key gets no answer instead of a false one.
            annotations=t.get("annotations"),
            # A fresh dict per tool: one shared mapping would let a client or a
            # later edit mutate every marked tool at once.
            _meta=dict(ALWAYS_LOAD_META) if t["name"] in ALWAYS_LOADED else None,
        )
        for t in tools
    ]
    # Local-only tool, handled by letapis-mcp, not letapis-core.
    surface.append(fetch_file_tool())
    return surface


def fetch_file_tool() -> types.Tool:
    """`fetch_file` as this proxy offers it: over several engines it takes `engine` too."""
    if _engines is None or not _engines.several:
        return FETCH_FILE_TOOL
    return types.Tool(
        **_engines.with_parameter(
            {
                "name": FETCH_FILE_TOOL.name,
                "description": FETCH_FILE_TOOL.description,
                "inputSchema": _fetch_file_schema(),
            }
        )
    )


def _fetch_file_schema() -> dict[str, Any]:
    return FETCH_FILE_TOOL.model_dump(by_alias=True)["inputSchema"]


def failure_words(error: Exception) -> str:
    """Why the engine could not be used, in the words the agent is given."""
    outcome = outcome_of(error)
    return describe(outcome) if outcome else f"{type(error).__name__}: {error}"


async def tool_surface(client: Any, url: str) -> list[types.Tool]:
    """The tools to show the agent: the engine's, or the outage surface saying why not.

    The client keeps the list and the degraded surface keeps nothing: a session that
    starts before letapis-core is up recovers on the next tools/list request instead
    of being stuck with the probe tool.
    """
    try:
        tools = (await client.tool_list()).tools
        surface = surface_of(tools)

        # A pinned name the engine no longer serves is the quiet failure this
        # guards: the proxy keeps working, the caller keeps its window, and the tool
        # meant to stay loaded has become deferred with nobody told. Renames happen
        # engine-side, where this file is not read.
        served = {t["name"] for t in tools} | {FETCH_FILE_TOOL.name}
        unknown = [name for name in ALWAYS_LOADED if name not in served]
        if unknown:
            sys.stderr.write(
                f"[letapis-mcp] WARNING: always-loaded names not served by letapis-core: "
                f"{', '.join(unknown)} — they are deferred like everything else. "
                f"Renamed or removed upstream? Fix ALWAYS_LOADED in server.py\n"
            )

        # Say which names were actually pinned, not just how many tools loaded:
        # the pair (list, engine surface) is what decides it, and both move.
        pinned_note = ", ".join(sorted(set(ALWAYS_LOADED) & served)) or "none"
        sys.stderr.write(
            f"[letapis-mcp] Loaded {len(surface)} tools ({len(tools)} from letapis-core "
            f"+ 1 local), always-loaded: {pinned_note}\n"
        )
        sys.stderr.flush()

        return surface
    except Exception as e:
        outcome = outcome_of(e)
        failure = failure_words(e)
        journal.record(
            url, "tools/list", log_fields(outcome) if outcome else f"error={type(e).__name__}"
        )
        return [
            types.Tool(
                name="letapis_status",
                description=(
                    f"letapis-core did not answer at {url} when this tool list was made. "
                    f"Error: {failure[:500]}. "
                    "The letapis tools are not listed. "
                    "Call this tool to check again: once letapis-core answers, its "
                    "tools are listed in this session. "
                    + (
                        refused_advice(outcome)
                        or "If it still does not answer, ask the user to check that "
                        "letapis-core is running."
                    )
                ),
                inputSchema={"type": "object", "properties": {}},
                # Pinned unconditionally, and not via ALWAYS_LOADED: this tool
                # IS its description. The address and the error live nowhere else,
                # so a deferred one leaves the caller a bare name at the exact
                # moment it is already confused — and one more call to learn why is
                # how an agent decides letapis is not worth the trouble and leaves
                # for grep (the reason the whole surface is success-shaped, above).
                # It costs nothing while the engine is up: then this tool does not
                # exist at all.
                _meta=dict(ALWAYS_LOAD_META),
            ),
            fetch_file_tool(),
        ]


async def after_answer(
    engine: Engine, result: dict[str, Any], via: str, stale: ToolList | None
) -> None:
    """Everything that follows an engine answer, in one place.

    The three rules live here, in one copy instead of one per handler: forget a list the
    answer says is dead, replace it when its term is over, announce the set the client is
    shown. The step runs after the answer is in hand, so a reload that fails is journaled and
    silent and can never replace the answer the engine gave, and it runs for every
    handler that reads the engine — `tools/call`, `tasks/get`, `tasks/cancel` — so a change
    learned while polling a task is announced too.

    The reload of an expired list runs behind the answer, so a hung engine does not hold it.

    `result` is the answer the handler will return; `via` names the call it answers, which is
    what the journal records when the reload itself fails; `stale` is the list that call routed
    by, or `None` when the route had none to age (the status probe and the file fetch). Passing
    the list itself, instead of asking the client for its current one, is what keeps the rule
    «one reload per expired list» true for calls made around the same expiry: the second caller
    finds its stale list already replaced and asks nothing.
    """
    client = engine.client
    if result.get("status") in ("unavailable", "engine_error"):
        client.forget_tool_list()
    config = getattr(client, "config", None)
    if stale is not None and config is not None and not stale.is_fresh(config.server.tools_ttl_seconds):
        if engine.name not in _following:
            task = _following[engine.name] = asyncio.create_task(_reload_behind(engine, stale, via))
            task.add_done_callback(lambda _, name=engine.name: _following.pop(name, None))
        return
    await _announce(engine, via)


async def _reload_behind(engine: Engine, stale: ToolList, via: str) -> None:
    try:
        await engine.client.reload_tool_list(stale)
    except Exception as e:
        outcome = outcome_of(e)
        journal.record(
            engine.url, f"list refresh via {via}",
            log_fields(outcome) if outcome else f"error={type(e).__name__}",
        )
        return
    await _announce(engine, via)


async def _announce(engine: Engine, via: str) -> None:
    try:
        await announce_if_changed()
    except Exception as e:
        # A refused notification must not replace the answer; that head is told again next time.
        journal.record(engine.url, f"announce via {via}", f"kind=announced-failed error={type(e).__name__}")


async def stop_following() -> None:
    """Cancel the reloads still running and wait them out, so none outlives its client."""
    running = list(_following.values())
    for task in running:
        task.cancel()
    await asyncio.gather(*running, return_exceptions=True)


async def get_task(engine: Engine, task_id: str) -> dict[str, Any]:
    """The engine's record for `task_id`, read through the one route every handler shares.

    One function answers `tools/call`, `tasks/get` and `tasks/cancel` alike, so the record
    and the tool list it was routed by are always the pair the client holds.
    """
    return await answer_call(
        engine, "get_operation", {"operation_id": task_id}, via=f"tasks/get {task_id}"
    )


async def answer_call(
    engine: Engine,
    name: str,
    arguments: dict[str, Any],
    via: str | None = None,
) -> dict[str, Any]:
    """What the agent hears for calling the engine's tool `name`, plus the step after it.

    The route itself: ask the engine through the list the client keeps, shape the answer
    (search results gain local paths), and hand the finished answer to `after_answer`, which
    forgets, refreshes and announces. `via` names the call for the journal and defaults to the
    tool call the name implies, so `tasks_get` can say so.
    """
    client, url = engine.client, engine.url
    stale = client.kept_tool_list()
    try:
        result = await client.call_tool(name, arguments)
        # Transform search results to add local paths
        if name in ("search", "vector_search_nodes"):
            result = _transform_search_results(result, engine.paths)
    except Exception as e:
        outcome = outcome_of(e)
        if outcome is None:
            result = {
                "status": "error",
                "message": (
                    f"Unexpected proxy error calling letapis-core for '{name}': {e}. "
                    "Retry once; if it persists, report it to the user instead of "
                    "falling back to manual search."
                ),
            }
        else:
            journal.record(url, f"call {name}", log_fields(outcome))
            # Only a call the client did not retry raises a transport error, and such a call
            # may have started work the engine is still doing.
            result = engine_failure(
                outcome, url=url, asked_for=f"'{name}'", may_still_run=True
            )
    await after_answer(engine, result, via or f"tools/call {name}", stale)
    return result


async def call_tool(
    ctx: ServerRequestContext, params: types.CallToolRequestParams
) -> types.CallToolResult | dict[str, Any]:
    """Handle tool calls by proxying to letapis-core REST API."""
    _keep_view(ctx)
    name, arguments = params.name, params.arguments or {}

    # Status probe tool (returned when letapis-core is down).
    # Success-shaped: an expected/recoverable state must not be
    # isError — early isError teaches the agent to abandon letapis entirely.
    engines = get_engines()
    if name == "letapis_status":
        # The probe asks the engine now and keeps nothing to age, so its own answer goes to
        # `after_answer` with `stale=None`: forget if the engine is down, announce if the set
        # it reported differs from what was shown.
        result = _said_of_arguments(await status_of(engines), arguments, engines.several)
    else:
        result = await _ask_named_engine(engines, name, arguments)
    # A call that asked for a task and started an engine operation answers with the
    # CreateTaskResult instead of the `running` body; the task id is the operation id, so
    # `tasks/get` below reads the same record without any proxy-side storage.
    if tasks.task_requested(ctx.meta, ctx.protocol_version):
        as_task = tasks.create_task(result)
        if as_task is not None:
            return as_task
    return _to_call_result(result)


async def _ask_named_engine(
    engines: Engines, name: str, arguments: dict[str, Any]
) -> dict[str, Any]:
    """The answer of the engine the call names, or of all; or why no engine was asked."""
    chosen = engines.named(name, arguments)
    if isinstance(chosen, dict):
        return chosen
    asked, arguments = chosen
    if len(asked) > 1:
        return await _ask_all(engines, asked, name, arguments)
    answer = await _ask_one(engines, asked[0], name, arguments)
    return engines.elsewhere(asked[0], name, answer)


async def _ask_one(
    engines: Engines, engine: Engine, name: str, arguments: dict[str, Any]
) -> dict[str, Any]:
    """One engine's answer, signed with its name; a failure of the proxy itself is an answer too."""
    try:
        result = await _answer_of(engines, engine, name, arguments)
    except Exception as e:
        journal.record(engine.url, f"call {name}", f"error={type(e).__name__}")
        result = engines.broken(engine, name, e)
    return engines.signed(engine, result)


def unknown_to_the_proxy(tool: str, known: dict[str, Any], unknown: list[str]) -> dict[str, Any]:
    """The refusal of a tool of the proxy's own to arguments it does not know."""
    return {
        "status": "unknown_parameter",
        "message": (
            f"{tool} does not know: {', '.join(unknown)}. It reads: {', '.join(known)}. "
            "Nothing was done."
        ),
    }


def _said_of_arguments(
    status: dict[str, Any], arguments: dict[str, Any], several: bool
) -> dict[str, Any]:
    """`letapis_status` with a word on the arguments it was sent.

    A head recovers by this tool, and no argument changes its answer, so it is never refused.
    """
    said = [status["message"]]
    if several and PARAMETER in arguments:
        said.append(f"This is about every engine, whichever `{PARAMETER}` names.")
    if ignored := [a for a in arguments if not (several and a == PARAMETER)]:
        said.append(f"letapis_status takes no arguments; ignored: {', '.join(ignored)}.")
    return {**status, "message": " ".join(said)}


async def _answer_of(
    engines: Engines, engine: Engine, name: str, arguments: dict[str, Any]
) -> dict[str, Any]:
    if name == "fetch_file":
        unknown = undeclared(_fetch_file_schema(), arguments)
        if unknown == [PARAMETER]:
            result = one_engine_only(name)
        elif unknown:
            result = unknown_to_the_proxy(name, fetch_file_tool().input_schema["properties"], unknown)
        else:
            result = await fetch_into_cache(engine.client, engine.paths, engine.url, arguments)
            await after_answer(engine, result, f"tools/call {name}", None)
    elif (result := await engines.refusal(engine, name, arguments)) is None:
        # `answer_call` is the route and runs the step; the forget rule lives in one place.
        result = await answer_call(engine, name, arguments)
    return result


async def _ask_all(
    engines: Engines, asked: list[Engine], name: str, arguments: dict[str, Any]
) -> dict[str, Any]:
    """Every engine's answer side by side; one that is late is named and not waited for."""
    shares = {e.name: engines.share(e, name, arguments) for e in asked}
    calls = {
        e.name: asyncio.ensure_future(_ask_one(engines, e, name, shares[e.name])) for e in asked
    }
    try:
        await asyncio.wait(calls.values(), timeout=engines.all_timeout)
        answers = {}
        for engine in asked:
            if not (call := calls[engine.name]).done():
                journal.record(engine.url, f"call {name}", "kind=late asked=all")
                answers[engine.name] = engines.late(engine, name)
            else:
                answers[engine.name] = call.result()
        lowered = any(s.get("limit") != arguments.get("limit") for s in shares.values())
        return engines.gathered(answers, lowered)
    finally:
        for call in calls.values():
            call.cancel()


async def status_of(engines: Engines) -> dict[str, Any]:
    """`letapis_status`: every engine asked now; over several, the words name each."""
    asked = list(engines.by_name.values())
    answers = await asyncio.gather(
        *(engine_status(e.client, e.url, engines.patience) for e in asked)
    )
    for engine, answer in zip(asked, answers):
        await after_answer(engine, answer, "tools/call letapis_status", None)
    if not engines.several:
        return answers[0]
    alive = any(a["status"] == "success" for a in answers)
    return {
        "status": "success" if alive else "unavailable",
        "message": " ".join(f"{e.name}: {a['message']}" for e, a in zip(asked, answers)),
    }


_subscriptions = InMemorySubscriptionBus()
"""Every `subscriptions/listen` stream the proxy serves fans out from this bus.

The 2026-07-28 wire allows no bare change notification on the connection (the SDK's
`server/connection.py` discards one with a debug log); the spec's only route to a v2
client is the listen stream it opened, and the bus is what carries it.
"""

def _input_schema(name: str) -> dict[str, Any] | None:
    """A tool's schema from the lists in hand: without it the SDK lists the tools before each call."""
    if _engines is None:
        return None
    if name == FETCH_FILE_TOOL.name:
        return fetch_file_tool().input_schema
    held = _engines.kept_tool_list()
    return (held.schema(name) or None) if held else None


class _BridgeServer(Server):
    """The introduction is read off the default engine each time, and the fallback init options
    match the stdio branch's explicit ones.

    The streamable-HTTP session manager serves sessions without init options (the runner
    builds them off the server itself), and the SDK default would answer a handshake-era
    HTTP client `tools.listChanged=false` while the stdio branch advertises true.
    """

    @property
    def instructions(self) -> str | None:
        if _engines is None:
            return self._instructions
        return _engines.introduction(getattr(_engines.default.client, "instructions", None))

    @instructions.setter
    def instructions(self, value: str | None) -> None:
        self._instructions = value

    def create_initialization_options(self, notification_options=None, **kwargs):
        return super().create_initialization_options(
            notification_options or NotificationOptions(tools_changed=True), **kwargs
        )


server = _BridgeServer(
    "letapis",
    on_list_tools=list_tools,
    on_call_tool=call_tool,
    on_subscriptions_listen=ListenHandler(_subscriptions),
    get_tool_input_schema=_input_schema,
)

# The tasks extension is advertised through the server's extension map, and its
# methods are served from the engine's operation data (`task_id := operation_id`).
server.extensions[tasks.TASK_EXTENSION_ID] = {}
_ledger = _SessionLedger(server)


def _task_owner(task_id: str) -> tuple[Engine, str]:
    """The engine a task runs on and the task's number there."""
    if (owner := get_engines().operation(task_id)) is None:
        raise tasks.unknown_task_error()
    return owner


# `tasks/result` is not a method of the 2026-07-28 revision (the methods are
# tasks/get, tasks/update, tasks/cancel) — the route is dropped; `tasks/get` carries the result.
async def tasks_get(ctx: ServerRequestContext, params: types.GetTaskRequestParams) -> dict[str, Any]:
    """`tasks/get`: the contract `GetTaskResult` read off the engine's record; an unknown id
    answers as a JSON-RPC error, not as a failed task (the engine's 404 is the source).

    The record comes from `get_task`, the route every handler shares, so the step that follows
    an answer — forget, refresh, announce — runs here too, and a set change learned while
    polling a task reaches the head as it would from any other call. The head's view is kept
    from this request, the way `tools/call` keeps it: the notification has to reach the head
    that asked, not whichever one the last tool call came from.
    """
    _keep_view(ctx)
    engine, number = _task_owner(params.task_id)
    answer = get_engines().signed(engine, await get_task(engine, number))
    return {**tasks.get_task(params.task_id, answer), "taskId": params.task_id}


async def tasks_cancel(
    ctx: ServerRequestContext, params: types.CancelTaskRequestParams
) -> dict[str, Any]:
    """`tasks/cancel`: the contract's empty acknowledgement after the engine confirms.

    The record is read first: a finished operation is not sent to
    `cancel_operation` — its task stays completed/failed — and `cancelling` surfaces through
    `tasks/get` as `working`, never as a premature `cancelled`. Both engine reads go through
    the shared route, so each carries the step after its answer. The cancelling head's view is
    kept from this request too, the way `tools/call` and `tasks/get` keep it: a cancel is a
    request whose announcement has to be able to aim at the head that made it.
    """
    _keep_view(ctx)
    engine, number = _task_owner(params.task_id)
    answer = await get_task(engine, number)
    task = tasks.task_for_answer(params.task_id, answer)
    if task["status"] in ("working", "input_required"):
        await answer_call(
            engine,
            "cancel_operation",
            {"operation_id": number},
            via=f"tasks/cancel {params.task_id}",
        )
    return tasks.cancel_ack()


server.add_request_handler("tasks/get", types.GetTaskRequestParams, tasks_get)
server.add_request_handler("tasks/cancel", types.CancelTaskRequestParams, tasks_cancel)


async def announce_if_changed() -> None:
    """Tell every connected head of this bridge what its view has not yet shown it."""
    await _tell_heads(
        _hosts,
        get_engines().kept_tool_list(),
        _ledger.live_ids(),
        lambda: _subscriptions.publish(ToolsListChanged()),
        _held,
    )


async def _tell_heads(
    hosts: dict[str, _HostView],
    kept: ToolList | None,
    live: frozenset[str] | None,
    publish: Callable[[], Awaitable[None]],
    held: list[list[types.Tool]] | None = None,
) -> None:
    """Tell every head whose kept list shows it something new to list the tools again.

    Only a list loaded successfully is compared: on a failure the host would list the
    outage surface and lose the tools it still holds, which answer again on their own.
    Each head's view is marked before its write and unmarked if that write fails, because
    a surface the head was never told about is still unshown; the heads already told are
    not told again. Errors are gathered and the first raised at the end, so one head's
    refused write does not keep the others from hearing.
    """
    _prune_ended(hosts, live)
    if kept is None or not hosts:
        return
    surface = surface_of(kept.tools)
    marked: list[tuple[_HostView, list[types.Tool] | None]] = []
    for view in hosts.values():
        if view.shown is None or view.shown == surface:
            continue
        marked.append((view, view.shown))
        view.shown = surface
    unheard = list(held or ())
    if not marked and all(one == surface for one in unheard):
        return
    if held is not None:
        held[:] = [surface]
    errors: list[BaseException] = []
    # Two channels, one per protocol era: the session write is how a handshake-era
    # client is told (and the SDK discards it on a 2026-07-28 connection, without
    # raising); the bus publish is the only route that wire allows, delivering the
    # event to every `subscriptions/listen` stream this server serves — once per
    # change, not once per head, or every listener would hear the same event twice.
    for view, _previous in marked:
        try:
            await view.session.send_tool_list_changed()
        except BaseException as e:
            view.shown = _previous
            errors.append(e)
    try:
        await publish()
    except BaseException as e:
        # The bus is the only channel a modern head hears: a failed publish leaves every
        # head told this round unshown, so the next ask tells them again.
        for view, previous in marked:
            view.shown = previous
        if held is not None:
            held[:] = unheard
        errors.append(e)
    if errors:
        raise errors[0]


def _outage_surface_shown() -> bool:
    shown = [view.shown for view in _hosts.values() if view.shown is not None]
    return any(t.name == "letapis_status" for surface in [*shown, *_held] for t in surface)


async def watch_engine(period: float) -> None:
    """Every `period` seconds: ask an engine whose tools are not held now, tell heads the news.

    Also while a head is shown the outage surface. Without this a head gets the tools of an engine
    that came up late, or changed while its list was forgotten, only after somebody calls it.
    Each engine has a watch of its own: one that hangs must not hold the news of another.
    """
    await asyncio.gather(*(_watch_one(e, period) for e in get_engines().by_name.values()))


async def _watch_one(engine: Engine, period: float) -> None:
    while True:
        await asyncio.sleep(period)
        _prune_ended(_hosts, _ledger.live_ids())
        # Never heard: its account is what the next head to connect is given.
        unheard = engine is get_engines().default and engine.known_tool_list() is None
        if not _hosts and not unheard:
            continue
        try:
            if engine.client.kept_tool_list() is None or _outage_surface_shown():
                await engine.client.tool_list_now()
            # Asked or not: a list may have been loaded by a `tools/list` that did not wait for it.
            await announce_if_changed()
        except Exception:
            pass  # the next period's business


async def engine_status(client: Any, url: str, patience: float) -> dict[str, Any]:
    """What `letapis_status` answers: the engine asked now for its tool list."""
    try:
        tool_list = await within(patience, client.tool_list_now())
    except Exception as e:
        outcome = outcome_of(e)
        journal.record(
            url, "letapis_status", log_fields(outcome) if outcome else f"error={type(e).__name__}"
        )
        return _core_unavailable_result(url, failure_words(e), refused_advice(outcome))
    return {
        "status": "success",
        "message": (
            f"letapis-core answers at {url} with {len(tool_list.routes)} tools, and they "
            "are listed in this session now. Call the tool you needed."
        ),
    }


def _core_unavailable_result(url: str, reason: str, advice: str | None) -> dict[str, Any]:
    """Success-shaped guidance for the expected 'letapis-core is down' state."""
    return {
        "status": "unavailable",
        "message": (
            f"letapis-core is not reachable at {url} ({reason[:500]}). "
            f"This is recoverable: {advice or 'ask the user to start letapis-core.'} Then call "
            "letapis_status — once the engine answers, its tools are listed in this session."
        ),
    }


async def fetch_into_cache(
    client: Any, paths: PathHandler, url: str, arguments: dict[str, Any]
) -> dict[str, Any]:
    """What the agent hears for `fetch_file`: a local path, or why there is none."""
    path = arguments.get("path", "")
    if not path:
        return {"status": "error", "error": "Path required"}

    # `None` rather than `[]` when nothing was asked for: an empty list is a caller
    # saying «reveal these none», and the engine would have to tell that from silence
    # for no reason at all.
    reveal = arguments.get("reveal") or None

    # A MAPPING is answered here, and only a mapping. It says «the engine's /a/b is my
    # /x/y» — this head's own configuration about a tree already on this head's disk,
    # which it can open without a proxy at all. Hiding governs what the ENGINE hands
    # out; it cannot govern a filesystem somebody already has.
    if mapped := paths.map_path(path):
        return {
            "status": "success",
            "local_path": mapped,
            "cached": True,
        }

    # The CACHE is not answered here, and that is the whole visibility rule on this
    # surface. A cached file is one the engine handed over once, to one request that
    # named what it needed; answering a later request out of it makes permission a
    # property of this process's history rather than of the request being answered,
    # and the engine's own rule says the opposite — a call that names nothing gets the
    # originals, under every circumstance. The leak needed no bad faith: the second
    # answer looked exactly like the first, and the only thing missing from it was the
    # question nobody asked.
    #
    # Deciding it here instead would be worse in a quieter way: this proxy would hold a
    # second copy of a rule that lives in the engine, and the two would part company
    # the first time a folder's mark changed. Stamping the cache entry with the scope
    # that filled it has the same disease with a longer fuse — the entry outlives the
    # mark that justified it, and goes on demanding a `reveal` nobody needs any more,
    # or granting one everybody now does.
    #
    # The price is a round trip per repeat call of the same path, paid in full and on
    # purpose. `fetch_file` is called about once per path — an agent fetches to get a
    # local name and then reads that name — so this buys correctness with a cost the
    # surface barely feels.

    # Fetch from server
    try:
        content = await client.fetch_file(path, reveal=reveal)
    except Exception as e:
        outcome = outcome_of(e)
        if outcome is not None and getattr(outcome, "code", None) != 404:
            journal.record(url, "fetch_file", log_fields(outcome))
            return engine_failure(outcome, url=url, asked_for=f"the content of {path}")
        # Actionable guidance: the path usually comes from a
        # search result — a miss means it's stale or mistyped, not that the
        # tool is broken. Steer the agent back to search, not to grep.
        return {
            "status": "error",
            "error": str(e),
            "path": path,
            "hint": (
                "Could not fetch this path. It should come verbatim from a "
                "letapis search result — re-run search to get a current path, or "
                "check list_folders that the file is indexed."
            ),
        }

    try:
        cache_path = paths.save_to_cache(path, content)
    except OSError as e:
        journal.record(url, "fetch_file", f"kind=local-cache error={type(e).__name__}")
        return {
            "status": "error",
            "error": str(e),
            "path": path,
            "message": (
                f"letapis-core delivered {path}, but this proxy could not write its local "
                f"copy: {e}. The path is fine; the proxy's cache directory "
                f"({paths.config.paths.fetch.cache_dir}) is not writable as needed — tell "
                "the user."
            ),
        }
    answer = {
        "status": "success",
        "local_path": str(cache_path),
        "size": len(content),
        "cached": True,
    }
    if cache_path != (usual := paths.get_cache_path(path)):
        answer["message"] = (
            f"{usual} is not a download of this proxy as it was made, so it was left as it is; "
            "the engine's text is in local_path."
        )
    return answer


def _to_call_result(result: dict[str, Any]) -> types.CallToolResult:
    """Convert dict result to CallToolResult."""
    text = json.dumps(result, indent=2, ensure_ascii=False)
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=text)],
    )


def _transform_search_results(result: dict[str, Any], paths: PathHandler) -> dict[str, Any]:
    """Transform search results, mapping paths to local where possible.

    Works with both compact (path only) and verbose (path + absolute_path) formats.
    Adds local_path only when it differs from path (i.e., mapping found).

    This one reads the cache and is still safe, which is worth saying since the same
    read is a leak one function up. The difference is what it decides:
    here nothing is granted, only NAMED. Every path it touches is already in the
    engine's own answer, and the engine applied visibility before answering — so this
    can hand a local name to a file the caller was already given, and to no other.

    The two local answers are asked SEPARATELY and the winner is named in
    `local_path_source`. They are different facts: a mapping is the head's own tree,
    openable without this proxy at all; a cache hit is a copy downloaded earlier and
    possibly stale. Fused into one string, `local_path` meant «somewhere local» and a
    head could not tell live source from an old download.
    """
    if "results" in result:
        for item in result["results"]:
            # Compact uses "path", verbose also has "absolute_path"
            path = item.get("absolute_path") or item.get("path")
            if not path:
                continue
            local, source = paths.map_path(path), "mapping"
            if local is None:
                local, source = paths.cached_path(path), "cache"
            # `local != path` keeps an answer that resolves to the same name off the
            # item: naming it would claim a local copy distinct from the engine's, and
            # there is none.
            if local is not None and local != path:
                item["local_path"] = local
                item["local_path_source"] = source
    return result


# =============================================================================
# Entry Point
# =============================================================================


async def probe_engine(client: Any, url: str | None = None) -> dict[str, Any]:
    """`GET /tools` once, for everything the startup needs out of it.

    One call, because a second is a second thing that can fail after the first
    succeeded. It carries the tool count for the startup log and the engine's
    own account of itself for `initialize`.

    An unreachable engine answers `{}` rather than raising: starting without a
    backend is settled behaviour here (see `_async_main`), and the session must
    keep its MCP server even when nothing is behind it. Given `url`, the failure is
    written to the proxy's log first, so its cause survives a recovery a moment later.
    """
    try:
        answer = await client.get_tools()
    except Exception as e:
        if url is not None:
            outcome = outcome_of(e)
            journal.record(
                url, "startup", log_fields(outcome) if outcome else f"error={type(e).__name__}"
            )
        return {}
    # Anything but an object is an engine that answered nothing usable, and reading
    # it as one killed the proxy before it could serve a single request.
    if not isinstance(answer, dict):
        if url is not None:
            journal.record(url, "startup", "kind=unusable what=not-an-object")
        return {}
    return answer


def build_initialization_options(instructions: str | None) -> InitializationOptions:
    """What the client is handed at `initialize`.

    `instructions` is the one piece of the engine's prose that survives tool
    deferral: a host over its schema budget sends bare tool names, and this
    string still lands whole. It is written and assembled ENGINE-side — the
    proxy knows the address and the path mapping, the engine knows the corpus —
    so nothing here rewrites it. Absent upstream stays absent: `None` keeps the
    field off the wire instead of showing an empty account as an account.
    """
    return InitializationOptions(
        server_name="letapis",
        server_version="1.0.0",
        capabilities=server.get_capabilities(
            notification_options=NotificationOptions(tools_changed=True),
            experimental_capabilities={},
        ),
        instructions=instructions,
    )


async def _open_services(config_path: str | None) -> Config:
    """The settings file turned into what the handlers serve from: record, caches, clients."""
    global _engines

    config = Config.load(config_path=config_path)

    journal.open_at((config.log.file or journal.default_path()) if config.log.enabled else None)

    listed = config.engines or {"letapis": config}
    engines = []
    for name, settings in listed.items():
        paths, client = PathHandler(settings), letapisClient(settings)
        paths.init_cache()
        await client.start()
        engines.append(Engine(name, client, paths, settings.server.url))
    _engines = Engines(
        engines, config.default_engine or "letapis", config.all_timeout_seconds,
        config.patience_seconds,
    )
    return config


async def _async_main(
    config_path: str | None = None, transport: str = "stdio", port: int | None = None
) -> None:
    """Async initialization and run."""
    if transport == "http" and port is None:
        # Refused by name, before anything is started: uvicorn makes no complaint of a `None`
        # port — it serves on whatever the OS picks, and nobody learns which.
        raise ValueError("--transport http requires a port")
    config = await _open_services(config_path)
    engines = get_engines()

    # Probe the backend for a friendly startup log, but NEVER exit on failure:
    # a session that starts before letapis-core must still get the MCP
    # server — list_tools serves the degraded letapis_status surface and
    # recovers automatically once the backend comes up. Exiting here left the
    # session with no letapis server at all, unrecoverable without a restart.
    # Only the default engine is waited for: one that hangs must not hold the start of the others.
    others = [
        asyncio.create_task(_probe_and_log(e))
        for e in engines.by_name.values() if e is not engines.default
    ]
    introduced = asyncio.create_task(_probe_and_log(engines.default))
    wait = engines.patience
    if transport == "stdio" and not engines.several:
        # A term set below the default is the person's own and shortens this one in proportion.
        wait = max(wait, min(STDIO_INTRODUCTION_SECONDS, wait * 10))
    await asyncio.wait([introduced], timeout=wait)

    watcher = asyncio.create_task(watch_engine(config.server.engine_poll_seconds))
    try:
        if transport == "http":
            import uvicorn
            from sse_starlette.sse import AppStatus

            sys.stderr.write(
                f"[letapis-mcp] Serving streamable HTTP on 127.0.0.1:{port} "
                "(/mcp, health at /health)\n"
            )
            sys.stderr.flush()
            # Left on, the drain cuts a started call off unanswered; the timeout ends the rest.
            AppStatus.disable_automatic_graceful_drain()
            await uvicorn.Server(
                uvicorn.Config(
                    build_http_app(),
                    host="127.0.0.1",
                    port=port,
                    timeout_graceful_shutdown=10,
                )
            ).serve()
        else:
            # Run MCP server with stdio transport
            async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
                await server.run(
                    read_stream,
                    write_stream,
                    build_initialization_options(server.instructions),
                )
    finally:
        for task in (watcher, introduced, *others):
            task.cancel()
        await stop_following()
        for engine in engines.by_name.values():
            await engine.client.stop()


async def _probe_and_log(engine: Engine) -> dict[str, Any]:
    """`probe_engine`, with a line on stderr saying whether the engine answered."""
    probe = await probe_engine(engine.client, engine.url)
    if probe:
        sys.stderr.write(
            f"[letapis-mcp] Backend OK: {engine.url} ({len(probe.get('tools', []))} tools)\n"
        )
    else:
        sys.stderr.write(
            f"[letapis-mcp] WARNING: Backend unreachable at {engine.url}. "
            "Starting anyway — tools will load when letapis-core comes up.\n"
        )
    sys.stderr.flush()
    return probe


def build_http_app():
    """The Starlette app `--transport http` serves: the streamable endpoint plus `/health`.

    `/health` answers a plain GET with 200 because that is how the panel's service card
    probes liveness, and a streamable endpoint proper may refuse a GET without MCP headers.
    """
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    async def health(_request):
        return JSONResponse({"status": "ok"})

    return server.streamable_http_app(
        host="127.0.0.1",
        streamable_http_path="/mcp",
        custom_starlette_routes=[Route("/health", health)],
    )


def parse_args(argv: list[str] | None = None):
    """The CLI contract: `--transport {stdio,http}`, stdio the default, http carrying `--port`."""
    import argparse

    parser = argparse.ArgumentParser(description="letapis MCP Server")
    parser.add_argument(
        "--config",
        "-c",
        type=str,
        default=None,
        help="Path to config file (YAML). Overrides LETAPIS_CONFIG env var.",
    )
    parser.add_argument(
        "--transport",
        choices=("stdio", "http"),
        default="stdio",
        help="How hosts reach the bridge (default: stdio).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Port to listen on; required with --transport http.",
    )
    args = parser.parse_args(argv)
    if args.transport == "http" and args.port is None:
        parser.error("--port is required with --transport http")
    return args


def main() -> None:
    """Run the MCP server."""
    import asyncio

    args = parse_args()

    sys.stderr.write("[letapis-mcp] Starting with dynamic tool schema...\n")
    sys.stderr.flush()

    asyncio.run(_async_main(config_path=args.config, transport=args.transport, port=args.port))


if __name__ == "__main__":
    main()
