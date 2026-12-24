# Keeping episodic memory healthy

Memory accumulates and nobody sweeps it. Every document you save with the right frontmatter, in a
folder marked as a source of episodes, becomes one — and so does everything you record
deliberately. Over months that grows into a corpus with orphans, empty stubs and claims that were
true once. This page is about auditing that corpus: what the scan looks at, and what each of its
verdicts is actually worth.

**The scan only ever reads.** It proposes; deleting and correcting stay separate, deliberate
steps that someone takes on purpose.

## When to run it

- Someone asks in so many words: "check the memory", "what has piled up", "audit the episodes".
- The corpus has grown past a couple of thousand episodes. There is no magic number — the point
  is that hand-knowledge of what is in there stops being reliable somewhere around that size.
- Right after a large batch of file renames or a folder reorganisation **that the engine did not
  watch happen** — one done while it was stopped, or outside the watched tree. Episodes remember
  where they came from; a move seen live is reconciled by itself, and one made behind the engine's
  back leaves the old address behind.

## How to run it

```python
op = mcp__<engine>__ena_hygiene_scan()                          # the standard pass
mcp__<engine>__get_operation(operation_id=op["operation_id"])   # report in result once done

mcp__<engine>__ena_hygiene_scan(with_graph=True)           # also flags `isolated` and `repeated_lesson`; slower
mcp__<engine>__ena_hygiene_scan(stale_factor=2, cap=100)   # widen or narrow what counts
```

**The scan runs in the background and the call does not return the report.** It hands back an
`operation_id`; the report arrives in `result` once `get_operation` answers `done: true`.
Reading the first answer as the result shows no findings, which looks exactly like clean memory.

`<engine>` is the server name from your own configuration — see [SKILL.md](../SKILL.md)
§ Addressing an engine. **Run this against the engine that holds your episodes**, which with
several registered is a choice, not a formality.

The engine runs the scan against its own store, so this works the same whether it sits on this
machine or elsewhere.

The report has two halves: a `summary` — how many episodes were scanned, the count per flag, and
coverage — and `candidates`, the shortlist per flag.

## Which corpus you are auditing

**Any engine with a marked folder of markdown accumulates episodes**, including one you set up
purely for someone else's documentation — mark a folder there and it grows a memory made of
*their* frontmatter. Why that happens and what it costs is in [memory](memory.md); what it means
here is that the audit is two jobs.

On the engine holding your work the flags below mean what they say. On a reference-only engine
expect most of what surfaces to be generated noise, and the remedy is the folder flag — clearing
`episodes` stops the source, which beats `episode: false` file by file in documents you do not
control.

`summary.scanned` tells you which of the two you are looking at.


## What each flag is worth

The scan sorts candidates; it does not judge them. The right action differs per flag, and several
are routinely misread as "delete this".

Three of the flags are about the file an episode came from, and they are kept apart because they
need opposite things done to them:

| Flag | What it means | What it is usually worth |
|---|---|---|
| `stale_pointer` | the file is alive, the episode points at where it used to be | the pointer is repairable, and the row says how. Never a forget: the content is intact |
| `no_carrier` | the episode has no file recorded at all | repairable too — a file can be written from the episode's own content |
| `orphan` | a file is recorded and it is nowhere on disk | `letapis doctor --apply` retires it: the record leaves recall, its text and its edges stay, and the mark comes off by itself if the file returns. Retiring does not bring the lost document back |
| `low_signal` | the body is empty or nearly so | a forget, when it is genuinely scaffolding or a stray note |
| `stale` | older than `stale_factor` × its kind's half-life — the multiplier is a parameter of the scan, not a constant | **not** a forget. Old is not wrong; a durable decision stays true for years. Read it and ask whether it still holds |
| `no_provenance` | the episode does not say where it came from | a labelling gap. Worth backfilling, never worth deleting over |
| `isolated` | the episode has no project, or is the only one in each of its projects, so nothing stands before or after it | informational, rarely actionable; a missing project is worth adding |
| `unchecked` | the record was written without being compared with memory: its writer passed `verdict: unchecked`, or the reranker or the search did not answer | a gap in the comparison, not in the record. Read it and decide whether it repeats something memory already holds |
| `repeated_lesson` | a lesson with at least `repeat_threshold` cases (default `3`) recorded against it. Only with `with_graph=True`; the row carries `cases` | the same lesson keeps being learned again, which means whatever it was meant to guard is not holding. The row is about that thing, not about the record |

**Rows about the carrier bring their own remedy with them**, so for those three the table above
is a summary rather than something to memorise:

```
id             episode-…
source_file    /vault/…/decision.md
address_field  source_path           # which field the address came from
resolves_to    /vault/…/decision.md  # for a moved file, where it actually is
repair         {automatic: …, how: "…"}
```

`repair.automatic` is the one to read first: `true` means the engine can mend it and `how` names
the move, `false` means the decision is yours.

The other flags — `low_signal`, `stale`, `no_provenance`, `unchecked`, `isolated`, `repeated_lesson` — carry no `repair` field,
because what to do about them is a judgement rather than a move: read the episode and decide.

**Two things the scan cannot do at all,** and it is honest about not doing them: it does not spot
contradictions, and it does not spot near-duplicates. Both need someone to read the shortlist and
notice "these two say opposite things" or "this same fact is here three times". That is the part
where the audit earns its keep, and it is not automated.

## Two rules that hold for every audit

**Propose, then act one at a time.** The forget call takes one record, named by the `id` the scan
row carries, and acts immediately. A query never selects what is forgotten: without an id the call
only answers with candidates. Surface the list, get an explicit go, act singly, and a record
forgotten by mistake comes back with `ena_restore_fact`.

**Report what was *not* scanned.** Contradictions and duplicates are outside the scan; a report
that stays quiet about them reads as full coverage and is not.

## Acting on the result

These are downstream of the audit, and none of them are part of it:

- `mcp__<engine>__ena_forget_fact(episode_id, reason)` — forget one record. It stays in the audit trail.
- `mcp__<engine>__ena_correct_fact(episode_id, new_text, reason)` — supersede a fact that has
  changed, keeping the link between the old claim and the new one.
- `mcp__<engine>__ena_restore_fact(episode_id)` — bring back a record forgotten by mistake.
- `mcp__<engine>__forget_folder` — soft-delete everything under a folder, for the case where a
  whole retired directory has left a cluster of orphans behind.

Their detail lives in [memory](memory.md).

## Mending what the scan found

The scan reads. Mending is a separate act, and there are two doors to it.

**From a session**, for the carrier faults — a record whose `.md` is missing, a pointer to a file
that moved:

```python
mcp__<engine>__memory_repair_carriers()              # dry: names what it would do
mcp__<engine>__memory_repair_carriers(apply=True)    # writes the missing files, repoints the rest
```

It is dry unless `apply=True` and deletes nothing.

**From a terminal**, for the full set:

```bash
letapis doctor --dry-run      # report only, writes nothing
letapis doctor --apply        # mend what has a mend
```

Repairing a memory is a rare act with a person behind it, so neither door is something to reach
for between two other things.

### What it mends, and what it only names

| | |
|---|---|
| a record with no date | the date is taken from its own file |
| a pointer to a file that moved | the pointer is repointed, and no content is copied |
| a record with no file at all | a file is written from the record's own content |
| a forgetting that never reached the file | it is written there, so a rebuild keeps it |
| an empty record | named only. Whether a record with nothing in it is worth keeping is your call |
| a record marked because its file left the disk | counted only. The mark is correct until the file returns, and it lifts itself when it does |

The dry run prints the same table with counts and ends with how many records `--apply` would
mend. Run it first; there is no reason not to.

### When it refuses to retire

A record whose file has left the disk is retired, and `--apply` does that for every such record in
one run. When too many lose their file together, the run retires none of them: a batch like that
usually means the vault's volume isn't mounted, and retiring on it would empty memory over a
network hiccup. The limit is one percent of the records with a usable address, and never fewer
than twenty.

The report then carries `carrier_check_refused: true` and a `carrier_refusal` block. `missing` is
how many carriers are gone in all, and `retirable` is how many this run would retire. The second
one is held against `limit`, so records retired by earlier runs never count. Check that the volume
is mounted, then run again.

Each check in `--json` also carries `would_land`: how many of the records it found the cure would
really apply to. It's counted on a refused run too, so you can read what an unblocked run would do.

### Where it looks for the config

Three places, in this order, and the first that answers wins:

1. `LETAPIS_CONFIG_FILE`, if set. This one is authoritative: named but missing is a refusal, not
   a reason to look further.
2. `./config.yaml` in the working directory.
3. `~/.config/letapis/config.yaml`, the fixed place, so the command works from any directory.

Nothing found in all three is a refusal that names what it checked. There are no silent defaults.
An engine that quietly started on an empty config would look like one that works badly, rather
than one that was never told where to look.

The third place is worth setting up once. With a config there, `letapis doctor` runs from
wherever you happen to be standing.

