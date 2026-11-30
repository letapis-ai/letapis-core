"""letapis MCP Server.

MCP server that proxies requests to letapis-core REST API.
Uses low-level Server API for dynamic tool registration.
"""

from __future__ import annotations

import asyncio
import json
import sys
from typing import Any

import mcp.server.stdio
from mcp import types
from mcp.server import ServerRequestContext
from mcp.server.lowlevel import NotificationOptions, Server
from mcp.server.models import InitializationOptions
from mcp.server.session import ServerSession
from mcp.server.subscriptions import InMemorySubscriptionBus, ListenHandler
from mcp.shared.subscriptions import ToolsListChanged

from letapis_mcp import journal, tasks
from letapis_mcp.answers import (
    describe,
    engine_failure,
    log_fields,
    outcome_of,
)
from letapis_mcp.client import ToolList, letapisClient
from letapis_mcp.config import Config
from letapis_mcp.paths import PathHandler

# Global state (initialized on startup)
_client: letapisClient | None = None
_paths: PathHandler | None = None
_config: Config | None = None
_shown: list[types.Tool] | None = None
"""The tool surface the host was last given or told about; a surface unlike it is announced."""
_session: ServerSession | None = None
"""The host's session, kept from its latest request: a notification sent outside a request needs it."""


# The key a client reads to keep one tool's description loaded while the rest of the
# server's surface is deferred. Set per tool, it works independently of the
# server-level `alwaysLoad` in the client's MCP config.
ALWAYS_LOAD_META: dict[str, Any] = {"anthropic/alwaysLoad": True}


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

Use when Read tool fails on a path from search results.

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


def get_client() -> letapisClient:
    """Get the HTTP client."""
    if _client is None:
        raise RuntimeError("Client not initialized")
    return _client


def get_paths() -> PathHandler:
    """Get the path handler."""
    if _paths is None:
        raise RuntimeError("Paths not initialized")
    return _paths


def _url() -> str:
    return _config.server.url if _config else "unknown"


def _keep_session(ctx: ServerRequestContext) -> None:
    global _session
    _session = ctx.session


async def list_tools(
    ctx: ServerRequestContext, params: types.PaginatedRequestParams | None
) -> types.ListToolsResult:
    """List available tools, from the same tool list the calls are routed by."""
    global _shown
    _keep_session(ctx)
    _shown = await tool_surface(get_client(), _url())
    return types.ListToolsResult(tools=_shown)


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
    surface.append(FETCH_FILE_TOOL)
    return surface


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
                    "tools are listed in this session. If it still does not answer, "
                    "ask the user to check that letapis-core is running."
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
            FETCH_FILE_TOOL,
        ]


async def after_answer(
    client: Any, result: dict[str, Any], via: str, stale: ToolList | None
) -> None:
    """Everything that follows an engine answer, in one place (121.4 R1, round 2).

    The three rules each handler used to carry its own copy of live here: forget a list the
    answer says is dead, replace it when its term is over, announce the set the client is
    shown. The step runs after the answer is in hand, so a reload that fails is journaled and
    silent and can never replace the answer the engine gave (finding 1), and it runs for every
    handler that reads the engine — `tools/call`, `tasks/get`, `tasks/cancel` — so a change
    learned while polling a task is announced too (finding 2).

    `result` is the answer the handler will return; `via` names the call it answers, which is
    what the journal records when the reload itself fails; `stale` is the list that call routed
    by, or `None` when the route had none to age (the status probe and the file fetch). Passing
    the list itself, instead of asking the client for its current one, is what keeps the rule
    «one reload per expired list» true for calls made around the same expiry: the second caller
    finds its stale list already replaced and asks nothing.
    """
    if result.get("status") in ("unavailable", "engine_error"):
        client.forget_tool_list()
    if stale is not None:
        config = getattr(client, "config", None)
        if config is not None and not stale.is_fresh(config.server.tools_ttl_seconds):
            try:
                # One reload per stale list, however many callers find it expired: the client
                # joins a load in flight and returns the current list when the stale one was
                # already replaced.
                await client.reload_tool_list(stale)
            except Exception as e:
                outcome = outcome_of(e)
                if outcome is None:
                    raise
                journal.record(_url(), f"list refresh via {via}", log_fields(outcome))
                return
    await announce_if_changed()


async def get_task(client: Any, task_id: str) -> dict[str, Any]:
    """The engine's record for `task_id`, read through the one route every handler shares.

    `tasks/get` and `tasks/cancel` used to repeat the `get_operation` call inline, each with
    its own idea of what an answer means; `tools/call` had the third copy inside
    `answer_call`. One function now, so the record and the tool list it was routed by are
    always the pair the client holds (121.4 R1, round 2).
    """
    return await answer_call(
        client, _url(), "get_operation", {"operation_id": task_id}, via=f"tasks/get {task_id}"
    )


async def answer_call(
    client: Any,
    url: str,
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
    stale = client.kept_tool_list()
    try:
        result = await client.call_tool(name, arguments)
        # Transform search results to add local paths
        if name in ("search", "vector_search_nodes"):
            result = _transform_search_results(result)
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
    await after_answer(client, result, via or f"tools/call {name}", stale)
    return result


async def call_tool(
    ctx: ServerRequestContext, params: types.CallToolRequestParams
) -> types.CallToolResult | dict[str, Any]:
    """Handle tool calls by proxying to letapis-core REST API."""
    _keep_session(ctx)
    name, arguments = params.name, params.arguments or {}

    # Status probe tool (returned when letapis-core is down).
    # Success-shaped: an expected/recoverable state must not be
    # isError — early isError teaches the agent to abandon letapis entirely.
    if name == "letapis_status":
        # The probe asks the engine now and keeps nothing to age, so its own answer goes to
        # `after_answer` with `stale=None`: forget if the engine is down, announce if the set
        # it reported differs from what was shown.
        result = await engine_status(get_client(), _url())
        await after_answer(get_client(), result, f"tools/call {name}", None)
    elif name == "fetch_file":
        result = await fetch_into_cache(get_client(), get_paths(), _url(), arguments)
        await after_answer(get_client(), result, f"tools/call {name}", None)
    else:
        # `answer_call` is the route and runs the step; the forget rule lives in one place.
        result = await answer_call(get_client(), _url(), name, arguments)
    # 121.3: a call that asked for a task and started an engine operation answers with the
    # CreateTaskResult instead of the `running` body; the task id is the operation id, so
    # `tasks/get` below reads the same record without any proxy-side storage.
    if tasks.task_requested(ctx.meta, ctx.protocol_version):
        as_task = tasks.create_task(result)
        if as_task is not None:
            return as_task
    return _to_call_result(result)


_subscriptions = InMemorySubscriptionBus()
"""Every `subscriptions/listen` stream the proxy serves fans out from this bus.

The 2026-07-28 wire allows no bare change notification on the connection (the SDK's
`server/connection.py` discards one with a debug log); the spec's only route to a v2
client is the listen stream it opened, and the bus is what carries it.
"""

server = Server(
    "letapis",
    on_list_tools=list_tools,
    on_call_tool=call_tool,
    on_subscriptions_listen=ListenHandler(_subscriptions),
)

# 121.3: the tasks extension is advertised through the server's extension map, and its
# methods are served from the engine's operation data (`task_id := operation_id`).
server.extensions[tasks.TASK_EXTENSION_ID] = {}


# R1 decision: `tasks/result` is not a method of the 2026-07-28 revision (the methods are
# tasks/get, tasks/update, tasks/cancel) — the route is dropped; `tasks/get` carries the result.
async def tasks_get(ctx: ServerRequestContext, params: types.GetTaskRequestParams) -> dict[str, Any]:
    """`tasks/get`: the contract `GetTaskResult` read off the engine's record; an unknown id
    answers as a JSON-RPC error, not as a failed task (the engine's 404 is the source).

    The record comes from `get_task`, the route every handler shares, so the step that follows
    an answer — forget, refresh, announce — runs here too: before round 2 `tasks/get` had no
    announce at all, and a set change learned while polling a task was never told (finding 2).
    The session is kept from this request, the way `tools/call` keeps it: the notification has
    to reach the client that asked, not whichever one the last tool call came from.
    """
    _keep_session(ctx)
    return tasks.get_task(params.task_id, await get_task(get_client(), params.task_id))


async def tasks_cancel(
    ctx: ServerRequestContext, params: types.CancelTaskRequestParams
) -> dict[str, Any]:
    """`tasks/cancel`: the contract's empty acknowledgement after the engine confirms.

    The record is read first (R1 decision): a finished operation is not sent to
    `cancel_operation` — its task stays completed/failed — and `cancelling` surfaces through
    `tasks/get` as `working`, never as a premature `cancelled`. Both engine reads go through
    the shared route, so each carries the step after its answer (finding 2).
    """
    answer = await get_task(get_client(), params.task_id)
    task = tasks.task_for_answer(params.task_id, answer)
    if task["status"] in ("working", "input_required"):
        await answer_call(
            get_client(),
            _url(),
            "cancel_operation",
            {"operation_id": params.task_id},
            via=f"tasks/cancel {params.task_id}",
        )
    return tasks.cancel_ack()


server.add_request_handler("tasks/get", types.GetTaskRequestParams, tasks_get)
server.add_request_handler("tasks/cancel", types.CancelTaskRequestParams, tasks_cancel)


async def announce_if_changed() -> None:
    """Tell the host to list the tools again when the kept list shows it something new.

    Only a list loaded successfully is compared: on a failure the host would list the
    outage surface and lose the tools it still holds, which answer again on their own.
    """
    global _shown
    kept = get_client().kept_tool_list()
    if kept is None or _shown is None:
        return
    surface = surface_of(kept.tools)
    if surface == _shown:
        return
    if _session is None:
        return
    # Marked before the write so two concurrent callers send once; unmarked if the write
    # fails, because a surface the host was never told about is still unshown.
    previous, _shown = _shown, surface
    try:
        # Two channels, one per protocol era: the session write is how a handshake-era
        # client is told (and the SDK discards it on a 2026-07-28 connection, without
        # raising); the bus publish is the only route that wire allows, delivering the
        # event to every `subscriptions/listen` stream this server serves.
        await _session.send_tool_list_changed()
        await _subscriptions.publish(ToolsListChanged())
    except BaseException:
        _shown = previous
        raise


def _outage_surface_shown() -> bool:
    return _shown is not None and any(t.name == "letapis_status" for t in _shown)


async def watch_engine(period: float) -> None:
    """While the host is shown the outage surface, ask the engine every `period` seconds.

    The engine answering is the host's cue to list again: without this, a host that started
    before the engine gets its tools only after it calls `letapis_status` itself. A failed
    ask or a failed notification is the next period's business, never the proxy's end.
    """
    while True:
        await asyncio.sleep(period)
        if _session is None or not _outage_surface_shown():
            continue
        try:
            await get_client().tool_list_now()
            await announce_if_changed()
        except Exception:
            continue


async def engine_status(client: Any, url: str) -> dict[str, Any]:
    """What `letapis_status` answers: the engine asked now for its tool list."""
    try:
        tool_list = await client.tool_list_now()
    except Exception as e:
        outcome = outcome_of(e)
        journal.record(
            url, "letapis_status", log_fields(outcome) if outcome else f"error={type(e).__name__}"
        )
        return _core_unavailable_result(failure_words(e))
    return {
        "status": "success",
        "message": (
            f"letapis-core answers at {url} with {len(tool_list.routes)} tools, and they "
            "are listed in this session now. Call the tool you needed."
        ),
    }


def _core_unavailable_result(reason: str = "connection refused") -> dict[str, Any]:
    """Success-shaped guidance for the expected 'letapis-core is down' state."""
    return {
        "status": "unavailable",
        "message": (
            f"letapis-core is not reachable at {_url()} ({reason[:500]}). "
            "This is recoverable: ask the user to start letapis-core, then call "
            "letapis_status — once the engine answers, its tools are listed in this session."
        ),
    }


async def _handle_fetch_file(arguments: dict[str, Any]) -> dict[str, Any]:
    """Handle fetch_file tool - fetch from letapis-core and cache locally."""
    return await fetch_into_cache(get_client(), get_paths(), _url(), arguments)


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
    return {
        "status": "success",
        "local_path": str(cache_path),
        "size": len(content),
        "cached": True,
    }


def _to_call_result(result: dict[str, Any]) -> types.CallToolResult:
    """Convert dict result to CallToolResult."""
    text = json.dumps(result, indent=2, ensure_ascii=False)
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=text)],
    )


def _transform_search_results(result: dict[str, Any]) -> dict[str, Any]:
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
    head could not tell live source from an old download — the same fusion that let the
    cache read as a permission for three review rounds.
    """
    paths = get_paths()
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


async def _async_main(config_path: str | None = None) -> None:
    """Async initialization and run."""
    global _client, _paths, _config

    _config = Config.load(config_path=config_path)

    journal.open_at(
        (_config.log.file or journal.default_path()) if _config.log.enabled else None
    )

    _paths = PathHandler(_config)
    _paths.init_cache()

    _client = letapisClient(_config)
    await _client.start()

    # Probe the backend for a friendly startup log, but NEVER exit on failure:
    # a session that starts before letapis-core must still get the MCP
    # server — list_tools serves the degraded letapis_status surface and
    # recovers automatically once the backend comes up. Exiting here left the
    # session with no letapis server at all, unrecoverable without a restart.
    probe = await probe_engine(_client, _config.server.url)
    if probe:
        sys.stderr.write(
            f"[letapis-mcp] Backend OK: {_config.server.url} "
            f"({len(probe.get('tools', []))} tools)\n"
        )
    else:
        sys.stderr.write(
            f"[letapis-mcp] WARNING: Backend unreachable at {_config.server.url}. "
            "Starting anyway — tools will load when letapis-core comes up.\n"
        )
    sys.stderr.flush()

    watcher = asyncio.create_task(watch_engine(_config.server.engine_poll_seconds))
    try:
        # Run MCP server with stdio transport
        async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
            await server.run(
                read_stream,
                write_stream,
                build_initialization_options(probe.get("instructions")),
            )
    finally:
        watcher.cancel()
        await _client.stop()


def main() -> None:
    """Run the MCP server."""
    import argparse
    import asyncio

    parser = argparse.ArgumentParser(description="letapis MCP Server")
    parser.add_argument(
        "--config",
        "-c",
        type=str,
        default=None,
        help="Path to config file (YAML). Overrides LETAPIS_CONFIG env var.",
    )
    args = parser.parse_args()

    sys.stderr.write("[letapis-mcp] Starting with dynamic tool schema...\n")
    sys.stderr.flush()

    asyncio.run(_async_main(config_path=args.config))


if __name__ == "__main__":
    main()
