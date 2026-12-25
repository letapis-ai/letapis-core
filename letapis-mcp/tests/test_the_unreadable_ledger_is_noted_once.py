"""When the session ledger cannot be read, the bridge says so once — not on every walk.

Fail-open protects the live heads at the price of invisible ghosts; the price must not be
paid in total silence about it. With no journal file open stderr stands in for the record.
"""
from __future__ import annotations

from types import SimpleNamespace

from mcp.server.lowlevel import Server

import letapis_mcp.server as srv


def test_a_ledger_that_changed_shape_keeps_every_view_and_is_noted_exactly_once(capsys):
    # A manager exists but no longer carries the ledger: the SDK's shape moved under the proxy.
    ledger = srv._SessionLedger(SimpleNamespace(session_manager=SimpleNamespace()))

    answers = [ledger.live_ids() for _ in range(3)]

    assert answers == [None, None, None], answers
    lines = capsys.readouterr().err.count("session ledger unreadable")
    assert lines == 1, lines


def test_a_mode_with_no_manager_at_all_leaves_the_note_out_of_the_record(capsys):
    """The stdio shape: no registry exists by design, and a healthy session writes nothing."""
    ledger = srv._SessionLedger(Server("no-app-built"))

    assert ledger.live_ids() is None
    lines = capsys.readouterr().err.count("session ledger unreadable")
    assert lines == 0, lines
