"""Nothing this proxy remembers may decide what a later call is allowed to see.

The engine decides who may read what, per request. This process sits in front of it and
keeps things between calls — that is what a proxy is for — and every one of those things
is a chance to answer the current call out of an earlier one. It happened once already:
a file fetched by a call that named a hidden copy was handed to the next call that named
nothing, from the cache, without the engine being asked at all. The leak was invisible
from the outside — same bytes, same shape, `cached: true` — and the only thing missing
from the second answer was the question nobody put.

So the state is enumerated here rather than in prose, and every name has to carry a
reason. The polarity is the point, and it is the one `NOT_PROCESSING_FIELDS` uses in the
engine: a global added to the proxy tomorrow fails this file by existing, and gets in
only by someone writing down what it holds and why holding it is safe. The list of what
is DANGEROUS would have been the other choice, and it is the list that gets forgotten.
"""
from __future__ import annotations

import inspect

import letapis_mcp.client as cli
import letapis_mcp.server as srv

#: Module state the proxy keeps between calls, and why each one cannot decide a
#: permission. A name here is a promise, not a description.
REVIEWED_SERVER_STATE = {
    # The configured engines: for each its name, address, connection pool and path handler.
    # They say WHERE an engine is, never what a caller may read from it. A path handler owns
    # a fetch cache that no longer answers `fetch_file`: a cached file is one the engine
    # handed to ONE earlier request, and the permission went with that request. What it
    # still answers is a MAPPING, this head's own configuration about its own disk. An engine
    # also keeps its last tool list through an outage: names to show, never a permission.
    "_following": "the list reload running behind the answers, one per engine; it holds no answer",
    "_held": "tool surfaces heads without a session may hold; decides only whether to announce",
    "_engines": "where each engine is, its mapping, and the last tool list it gave",
    # The per-connection views: each head's session handle and the surface it was last
    # given or told about. Routing for announcements — which head hears «list again» —
    # never a permission: a call reads a view only to decide whether to tell THAT head
    # to list again, never what to run or what to return.
    "_hosts": "per-head view of the shown surface, so each head is told once and only it",
    # The reader of the transport's session ids. It keeps one bit, «already said the
    # registry cannot be read»: the proxy's own diagnostic, nothing of any caller's.
    "_ledger": "which sessions still live, plus the one-time note that it cannot tell",
    # The `subscriptions/listen` fan-out of the 2026-07-28 wire: the open streams of
    # this server and the events already queued on them. The one event kind it ever
    # carries is «list the tools again» — the content comes from the engine's answer to
    # the listing the notification triggers, never from here. No handler consults it to
    # decide whether to run a call or what to return: routing for the notification,
    # never a permission about a caller.
    "_subscriptions": "open listen streams and their queued change-events",
}

#: The same, one layer down. `_tool_list` is one answer of `GET /api/v1/tools`: the
#: surface the agent is shown and the method and endpoint each name is called at —
#: routing, not authorisation. It is dropped whenever the connection proves stale
#: (`test_connection_resilience`) and reloaded once when a call names a tool it lacks
#: (`test_one_tool_list_answers_the_agent`).
REVIEWED_CLIENT_STATE = {
    "config": "settings",
    "_client": "connection pool",
    "_tool_list": (
        "the engine's tool surface and name -> (method, endpoint), from one answer; "
        "the same for every caller of this proxy's key, routing, never permission"
    ),
    "_transport": "test seam for the pool",
    "last_tool_list": "the latest list loaded, names to show in an outage; never a permission",
    "instructions": "the engine's own account of itself, the same for every head",
    "_calls": (
        "requests in flight per connection pool. It decides only when a replaced pool is "
        "closed, and no call reads it to choose what it sends or returns"
    ),
    "_loading": (
        "the one load of the tool list in flight, which callers arriving meanwhile "
        "wait for; it ends as `_tool_list` and is gone, and holds nothing per caller"
    ),
    "retry_safe_not_declared": (
        "names this proxy calls retry-safe that the engine did not declare. "
        "A finding about the PROXY's own configuration, recomputed every time the "
        "tool list is reloaded. It gates nothing: no call consults it to decide "
        "whether to run, to retry, or what to return, so it cannot make a later "
        "request see anything an earlier one could not. It says a name answers to "
        "nothing — a statement about this proxy, never a permission about a caller."
    ),
}


def _module_state(module) -> set[str]:
    """Names the module keeps that are neither functions, classes, nor imports."""
    return {
        name
        for name, value in vars(module).items()
        if name.startswith("_")
        and not name.startswith("__")
        and not callable(value)
        and not isinstance(value, type)
        and not inspect.ismodule(value)
    }


def test_every_thing_the_server_keeps_has_been_reviewed():
    unreviewed = _module_state(srv) - set(REVIEWED_SERVER_STATE)

    assert not unreviewed, (
        f"new state kept between calls: {sorted(unreviewed)}. Say what it holds and why "
        "it cannot decide what a later call may see — or do not keep it."
    )


def _client_state() -> set[str]:
    """What one connection keeps, read off the assignments in its constructor."""
    src = inspect.getsource(cli.letapisClient.__init__)
    return {
        # The annotation travels with the name on an assignment like
        # `self._client: httpx.AsyncClient | None = None`, so it is cut off here —
        # otherwise the reviewed list would have to spell types it does not care about,
        # and a type change would read as new state.
        line.split("=")[0].strip().removeprefix("self.").split(":")[0].strip()
        for line in src.splitlines()
        if line.strip().startswith("self.")
    }


def test_every_thing_the_client_keeps_has_been_reviewed():
    unreviewed = _client_state() - set(REVIEWED_CLIENT_STATE)

    assert not unreviewed, (
        f"new per-connection state: {sorted(unreviewed)}. Same question as above."
    )


def test_the_server_list_is_not_a_list_of_things_that_stopped_existing():
    """The negative twin. A whitelist rots the other way too: a name left here after
    the state it described was removed makes the file look watchful while watching
    nothing, and the next reader trusts it."""
    assert set(REVIEWED_SERVER_STATE) <= _module_state(srv), (
        f"reviewed names the server no longer keeps: "
        f"{sorted(set(REVIEWED_SERVER_STATE) - _module_state(srv))}"
    )


def test_the_client_list_is_not_a_list_of_things_that_stopped_existing():
    """The same twin for the other list, and its absence was the point.

    One list had the reverse check and the other did not, so half this file could rot
    into a guard over nothing while the file as a whole read as watched. A pairing that
    holds in one place and not the other is worse than none: it is the reason nobody
    looks again.
    """
    assert set(REVIEWED_CLIENT_STATE) <= _client_state(), (
        f"reviewed names the client no longer keeps: "
        f"{sorted(set(REVIEWED_CLIENT_STATE) - _client_state())}"
    )
