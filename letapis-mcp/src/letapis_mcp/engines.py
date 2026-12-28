"""The engines one proxy serves: which one a call goes to, and one tool list made of theirs.

With one engine configured nothing here shows: no `engine` parameter, no extra field in an
answer. With several, every tool takes `engine`, and an answer names the engine it came from;
a tool that only looks things up also takes `all` and answers engine by engine.
"""
from __future__ import annotations

import asyncio
import copy
import re
import time
from collections.abc import Awaitable, Iterator
from dataclasses import dataclass
from typing import Any

import httpx

from letapis_mcp.client import ToolList

PARAMETER = "engine"

ALL = "all"
"""The value of `engine` that asks every engine."""

ALL_TOOLS = frozenset({
    "search", "blast_radius", "ena_get_context", "ena_list_forgotten", "get_knowledge_graph",
    "list_research_graphs", "list_folders", "list_groups", "list_orphaned_folders",
    "list_workspace_folders", "list_files_by_handler", "list_forgotten_documents",
    "ignore_patterns", "list_operations", "get_indexing_progress", "get_embedding_stats",
    "get_embedding_errors",
})
"""Tools that may be asked of every engine: they read, and need no address inside one engine.

Kept by hand, because an engine marks only its destructive tools: a new tool stays out until
somebody has seen that it writes nothing."""

ADDRESSED_READS = frozenset({
    "fetch_file", "get_operation", "folder_rules", "get_research_structure",
    "ena_walk_timeline", "ena_find_conflicts", "git_status", "workspace_browse",
})
"""Reads of a path or a number that belongs to one engine; missing here, it may be on another."""

ALL_RESULTS = 20
"""Results `all` brings from the engines together, shared equally between them."""

INTRODUCTION_LIMIT = 996
"""Characters of the text a head gets at `initialize`: the length known to arrive whole."""

_OPERATION_TOOLS = frozenset({"get_operation", "cancel_operation"})
_HOLDS_A_NUMBER = re.compile(r"(^|_)(op|operation)_id$")

_FINDS = {
    "search": ("results",),
    "blast_radius": ("definitions", "callers", "readers", "mentions", "registrations", "named_at"),
    "get_knowledge_graph": ("nodes",),
}
"""Where an answer keeps what it found, for tools whose `total` does not say it."""

NOT_ANSWERED = frozenset({"unavailable", "engine_error", "timeout", "dropped"})
_FAILED = NOT_ANSWERED | {"error"}


async def within(seconds: float, asked: Awaitable[Any]) -> Any:
    """The answer of `asked` within `seconds`; past them a timeout, while the asking goes on."""
    task = asyncio.ensure_future(asked)
    # Read even when nobody awaits it any more: an unread failure is a warning on stderr.
    task.add_done_callback(lambda t: t.cancelled() or t.exception())
    done, _ = await asyncio.wait([task], timeout=seconds)
    if not done:
        raise httpx.ReadTimeout(f"no answer in {seconds:g} s")
    return task.result()


@dataclass
class Engine:
    """One engine as the handlers use it."""

    name: str
    client: Any
    paths: Any
    url: str

    def known_tool_list(self) -> ToolList | None:
        """The last list this engine gave, kept through an outage so its tools do not flicker."""
        return self.client.last_tool_list


class Engines:
    """The configured engines by name, in the order of the settings file."""

    def __init__(
        self, engines: list[Engine], default: str, all_timeout: float = 25.0, patience: float = 2.0
    ) -> None:
        self.all_timeout = all_timeout
        self.patience = patience
        self.by_name = {e.name: e for e in engines}
        self.default = self.by_name[default]
        self.several = len(engines) > 1

    @property
    def url(self) -> str:
        """Where the engines are, in the words of an outage message."""
        if not self.several:
            return self.default.url
        return ", ".join(f"{e.url} ({e.name})" for e in self.by_name.values())

    def kept_tool_list(self) -> ToolList | None:
        """The list the heads are compared against; None when there is nothing to announce."""
        if not self.several:
            return self.default.client.kept_tool_list()
        return self._merged()

    async def tool_list(self) -> ToolList:
        """The list to show a head; raises the default engine's failure when no engine gave one.

        Past `patience` it is made of the last lists the engines gave, the default one or not, and
        with none ever given it raises a timeout: what comes later is announced.
        """
        if not self.several:
            if (held := self.default.client.kept_tool_list()) is not None:
                return held
            try:
                return await within(self.patience, self.default.client.tool_list())
            except httpx.TimeoutException:
                if (known := self.default.known_tool_list()) is None:
                    raise
                return known
        started = time.monotonic()
        asked = {
            e.name: asyncio.ensure_future(e.client.tool_list()) for e in self.by_name.values()
        }
        # Read even when nobody awaits it below: an unread failure is a warning on stderr.
        for task in asked.values():
            task.add_done_callback(lambda t: t.cancelled() or t.exception())
        pending = set(asked.values())
        while pending:
            left = self.patience - (time.monotonic() - started)
            if left <= 0:
                break
            _, pending = await asyncio.wait(
                pending, timeout=left, return_when=asyncio.FIRST_COMPLETED
            )
        if (merged := self._merged()) is not None:
            return merged
        return await within(0, asked[self.default.name]) if pending else await asked[self.default.name]

    def _merged(self) -> ToolList | None:
        lists = {e.name: e.known_tool_list() for e in self.by_name.values()}
        if not any(lists.values()):
            return None
        return ToolList(tuple(merged_tools(lists, self.default.name)), {})

    def named(
        self, tool: str, arguments: dict[str, Any]
    ) -> tuple[list[Engine], dict[str, Any]] | dict[str, Any]:
        """The engines a call goes to and the arguments that are theirs, or a refusal in words.

        More than one engine means `all`. An operation's number names its engine by itself.
        """
        if not self.several:
            return [self.default], arguments
        rest = {k: v for k, v in arguments.items() if k != PARAMETER}
        if tool in _OPERATION_TOOLS and isinstance(number := rest.get("operation_id"), str):
            owner, colon, bare = number.partition(":")
            if colon:
                if arguments.get(PARAMETER, owner) != owner:
                    return {
                        "status": "unknown_engine",
                        "message": (
                            f"The operation {number!r} is on the engine {owner}, and the call names "
                            f"{arguments[PARAMETER]!r}. Nothing was asked: leave `{PARAMETER}` out."
                        ),
                    }
                arguments = {**arguments, PARAMETER: owner}
                rest["operation_id"] = bare
        if PARAMETER not in arguments:
            return [self.default], arguments
        name = arguments[PARAMETER]
        if name == ALL:
            if tool in ALL_TOOLS:
                return list(self.by_name.values()), rest
            return {
                "status": "one_engine_only",
                "message": (
                    f"'{tool}' is asked of one engine at a time, so nothing was asked. Name one in "
                    f"`{PARAMETER}`: {', '.join(self.by_name)}."
                ),
            }
        engine = self.by_name.get(name) if isinstance(name, str) else None
        if engine is None:
            return {
                "status": "unknown_engine",
                "message": (
                    f"No engine is called {name!r}, so nothing was asked. Connected: "
                    f"{', '.join(self.by_name)}; without `{PARAMETER}` the call goes to "
                    f"{self.default.name}."
                ),
            }
        return [engine], rest

    async def refusal(
        self, engine: Engine, name: str, arguments: dict[str, Any]
    ) -> dict[str, Any] | None:
        """Why `engine` cannot take this call; None when the call may be made.

        Only here is it known which other engine has the parameter, and an older engine drops
        one it does not know and answers as if it were never sent.
        """
        if not self.several and PARAMETER not in arguments:
            return None
        # The kept list may be older than the engine, so its word is taken anew before refusing.
        held = await engine.client.routed(lambda kept: _fits(kept, name, arguments))
        if isinstance(held, dict):
            return held
        if not self.several:
            if name not in held.routes or PARAMETER in (held.schema(name).get("properties") or {}):
                return None
            return one_engine_only(name)
        if _fits(held, name, arguments):
            return None
        others = {e.name: known for e in self.by_name.values()
                  if e is not engine and (known := e.known_tool_list()) is not None}
        if name not in held.routes:
            having = [n for n, known in others.items() if name in known.routes]
            if not having:
                return None  # nobody has it: the client's own words for an unknown tool
            return {
                "status": "not_served",
                "message": (
                    f"The engine {engine.name} has no tool '{name}', so nothing was asked. "
                    f"It is on: {', '.join(having)}. Name one in `{PARAMETER}`."
                ),
            }
        said = []
        for parameter in _unknown(held, name, arguments):
            having = [n for n, known in others.items()
                      if parameter in (known.schema(name).get("properties") or {})
                      or parameter in known.unlisted(name)]
            said.append(f"'{parameter}' (" + (f"only on: {', '.join(having)}" if having
                                              else "no connected engine knows it") + ")")
        return {
            "status": "unknown_parameter",
            "message": (
                f"The engine {engine.name} does not know these parameters of '{name}': "
                f"{'; '.join(said)}. Nothing was "
                f"asked. Drop them or name another engine in `{PARAMETER}`."
            ),
        }

    def signed(self, engine: Engine, answer: dict[str, Any]) -> dict[str, Any]:
        """`answer` with the engine's name on it and on each of its results."""
        if not self.several:
            return answer
        signed = _with_owner(engine.name, answer)
        signed = {PARAMETER: engine.name, **signed, PARAMETER: engine.name}
        if isinstance(address := answer.get("fetch_file"), dict):
            signed["fetch_file"] = {**address, PARAMETER: engine.name}
        if isinstance(results := signed.get("results"), list):
            signed["results"] = [
                {PARAMETER: engine.name, **r, PARAMETER: engine.name} if isinstance(r, dict) else r
                for r in results
            ]
        return signed

    def elsewhere(self, engine: Engine, tool: str, answer: dict[str, Any]) -> dict[str, Any]:
        """`answer`, saying which engines were not asked when it is empty or lost.

        An empty answer of one engine reads as «there is no such thing» otherwise.
        """
        looked_up = tool in ALL_TOOLS
        failed = answer.get("status") in _FAILED and (looked_up or tool in ADDRESSED_READS)
        if not self.several or not (failed or found_nothing(tool, answer)):
            return answer
        others = ", ".join(name for name in self.by_name if name != engine.name)
        ways = f'Name one in `{PARAMETER}`' + (f', or "{ALL}"' if looked_up else "")
        return {**answer, "elsewhere": f"Asked only {engine.name}; also connected: {others}. {ways}."}

    def share(self, engine: Engine, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """The arguments one engine gets on `all`: its `limit` is at most its share of the answer."""
        known = engine.known_tool_list()
        declares = known is not None and "limit" in (known.schema(tool).get("properties") or {})
        if "limit" not in arguments and not declares:
            return arguments
        try:
            asked = int(arguments.get("limit", self.limit_per_engine))
        except (TypeError, ValueError):
            return arguments  # the engine says what is wrong with it
        return {**arguments, "limit": min(asked, self.limit_per_engine)}

    @property
    def limit_per_engine(self) -> int:
        return max(1, ALL_RESULTS // len(self.by_name))

    def late(self, engine: Engine, tool: str) -> dict[str, Any]:
        """What stands in the place of an engine that did not answer `all` in time."""
        return {
            PARAMETER: engine.name,
            "status": "timeout",
            "message": (
                f"The engine {engine.name} did not answer '{tool}' in {self.all_timeout:g} s. "
                f"Ask it alone to wait longer: {PARAMETER}=\"{engine.name}\"."
            ),
        }

    def broken(self, engine: Engine, tool: str, error: BaseException) -> dict[str, Any]:
        """What stands in the place of an engine whose call failed inside this proxy."""
        return {
            "status": "engine_error",
            "message": f"Unexpected proxy error asking {engine.name} for '{tool}': {error}.",
        }

    def gathered(self, answers: dict[str, dict[str, Any]], lowered: bool) -> dict[str, Any]:
        """The answer to `all`: each engine's own, side by side, and the silent ones by name.

        `lowered` says the engines got a smaller `limit` than the call had, or one it did not name.
        """
        together: dict[str, Any] = {PARAMETER: ALL}
        if silent := [n for n, a in answers.items() if a.get("status") in NOT_ANSWERED]:
            together["not_answered"] = silent
            together["message"] = (
                f"No answer from: {', '.join(silent)}. What is missing below may be there."
            )
        if lowered:
            together["limit_per_engine"] = self.limit_per_engine
        return {**together, "engines": answers}

    def introduction(self, theirs: str | None) -> str | None:
        """The text for `initialize`: the default engine's own, led by the engines' names."""
        if not self.several:
            return theirs
        ours = (
            f"Engines: {', '.join(self.by_name)}. `{PARAMETER}` picks one, {self.default.name} "
            f'without it; "{ALL}" asks every engine, for lookups only.'
        )
        if not theirs:
            return ours[:INTRODUCTION_LIMIT]
        room = INTRODUCTION_LIMIT - len(ours) - 2
        if len(theirs) > room:
            theirs = theirs[: max(0, room - 1)] + "…"
        return f"{ours}\n\n{theirs}"[:INTRODUCTION_LIMIT]

    def operation(self, number: str) -> tuple[Engine, str] | None:
        """The engine and its own number of the operation `number`; None when it names no engine here."""
        owner, colon, bare = number.partition(":")
        if not self.several or not colon:
            return self.default, number
        return (engine, bare) if (engine := self.by_name.get(owner)) is not None else None

    def with_parameter(self, tool: dict[str, Any]) -> dict[str, Any]:
        """A tool of the proxy's own, taking `engine` like the engines' tools do."""
        if not self.several:
            return tool
        return _with_engine(tool, list(self.by_name), self.default.name)


def one_engine_only(tool: str) -> dict[str, Any]:
    """The refusal of a proxy of one engine to a call that names an engine."""
    return {
        "status": "unknown_parameter",
        "message": (
            f"This proxy serves one engine and '{tool}' takes no `{PARAMETER}`, so nothing was "
            f"asked: the call would have gone to it whatever the name. Leave `{PARAMETER}` out."
        ),
    }


def found_nothing(tool: str, answer: dict[str, Any]) -> bool:
    """Whether a lookup answered and found nothing."""
    if tool not in ALL_TOOLS or "status" in answer and answer["status"] != "success":
        return False
    if tool == "ena_get_context":
        return (answer.get("raw") or {}).get("episode_count") == 0
    if (places := _FINDS.get(tool)) is not None:
        return any(p in answer for p in places) and not any(answer.get(p) for p in places)
    return answer.get("total") == 0


def _with_owner(owner: str, answer: dict[str, Any]) -> dict[str, Any]:
    """`answer` with the engine's name in front of every operation number it gives.

    The engine names an operation at any depth (a finished force_reindex carries the number of
    the pass it started in its `result`) and spells the number inside its advice
    («cancel_operation(…)»); a head copies it from either.
    """
    if not (numbers := set(_operation_numbers(answer))):
        return answer
    # Longest first: a number may begin with another one.
    spelled = re.compile("|".join(map(re.escape, sorted(numbers, key=len, reverse=True))))

    def owned(value: Any) -> Any:
        if isinstance(value, str):
            return spelled.sub(lambda number: f"{owner}:{number[0]}", value)
        if isinstance(value, dict):
            return {k: owned(v) for k, v in value.items()}
        return [owned(v) for v in value] if isinstance(value, list) else value

    return owned(answer)


def _operation_numbers(value: Any) -> Iterator[str]:
    """The numbers in the fields that hold one: `op_id`, `operation_id`, `indexing_operation_id`…"""
    if isinstance(value, list):
        for one in value:
            yield from _operation_numbers(one)
    elif isinstance(value, dict):
        for key, one in value.items():
            if isinstance(one, str) and one and _HOLDS_A_NUMBER.search(key):
                yield one
            else:
                yield from _operation_numbers(one)


def undeclared(schema: dict[str, Any], arguments: dict[str, Any]) -> list[str]:
    """Arguments `schema` does not declare; a schema that lists no properties declares nothing to judge by."""
    properties = schema.get("properties")
    if not isinstance(properties, dict):
        return []
    return [name for name in arguments if name not in properties]


def _unknown(held: ToolList, name: str, arguments: dict[str, Any]) -> list[str]:
    """Arguments the engine of the list `held` does not read in its tool `name`."""
    unlisted = held.unlisted(name)
    return [a for a in undeclared(held.schema(name), arguments) if a not in unlisted]


def _fits(held: ToolList, name: str, arguments: dict[str, Any]) -> bool:
    return name in held.routes and not _unknown(held, name, arguments)


def merged_tools(lists: dict[str, ToolList | None], default: str) -> list[dict[str, Any]]:
    """One definition per tool of any engine, in the default engine's words where it has the tool.

    A parameter only some of the engines with the tool declare is marked with their names. An
    engine that has given no list yet (`None`) stays among the names: its silence says nothing
    about its tools.
    """
    order = [default, *(name for name in lists if name != default)]
    tools: dict[str, dict[str, Any]] = {}
    having: dict[str, list[str]] = {}
    declaring: dict[str, dict[str, list[str]]] = {}
    for engine in order:
        for tool in (held.tools if (held := lists[engine]) is not None else ()):
            name = tool["name"]
            having.setdefault(name, []).append(engine)
            shown = tools.setdefault(name, copy.deepcopy(tool))
            for parameter, schema in ((tool.get("inputSchema") or {}).get("properties") or {}).items():
                ours = shown.setdefault("inputSchema", {"type": "object"}).setdefault("properties", {})
                ours.setdefault(parameter, copy.deepcopy(schema))
                declaring.setdefault(name, {}).setdefault(parameter, []).append(engine)
    for name, parameters in declaring.items():
        for parameter, engines in parameters.items():
            if engines == having[name]:
                continue
            schema = tools[name]["inputSchema"]["properties"][parameter]
            schema["description"] = f"Only on: {', '.join(engines)}. {schema.get('description', '')}".rstrip()
    return [
        _with_engine(tool, [e for e in lists if lists[e] is None or e in having[name]], default)
        for name, tool in tools.items()
    ]


def _with_engine(tool: dict[str, Any], names: list[str], default: str) -> dict[str, Any]:
    schema = dict(tool.get("inputSchema") or {"type": "object"})
    offered = default in names
    said = (
        f"Which letapis engine to ask; each holds its own corpus. Without it: {default}."
        if offered else f"Which letapis engine to ask; {default} does not have this tool."
    )
    if tool["name"] in ALL_TOOLS and len(names) > 1:
        names = [*names, ALL]
        said += f' "{ALL}": every engine, answers side by side.'
    schema["properties"] = {
        **(schema.get("properties") or {}),
        PARAMETER: {"type": "string", "enum": names, "description": said},
    }
    if not offered:
        schema["required"] = [*(schema.get("required") or []), PARAMETER]
    return {**tool, "inputSchema": schema}
