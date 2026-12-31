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

## How to run it

```python
report = mcp__<engine>__ena_hygiene_scan()                # the report itself, at once
mcp__<engine>__ena_hygiene_scan(stale_factor=2, cap=100)   # widen or narrow what counts
```

The report comes in the answer to the call. `act_on` stands first: the one sign that calls for something.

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
`episodes` takes the records of that folder out of memory, and setting it again brings them back;
the answer says so in `episodes_note`. That beats `episode: false` file by file in documents you do
not control.

`summary.scanned` tells you which of the two you are looking at.


## What each flag is worth

The scan sorts candidates; it does not judge them. The right action differs per flag, and several
are routinely misread as "delete this".

Four of the flags are about a file, and none of them asks you to forget the record:

| Flag | What it means | What it is usually worth |
|---|---|---|
| `orphan` | its own file is not on the disk | the engine takes such a record out by itself, and it is back with its file. If the report says that too many went at once, the record is **kept**: tell a person |
| `source_gone` | the document it names as its source is gone; the record itself is whole | nothing |
| `carrier_missing` | the disk did not answer | ask again later. It is not said that the file is gone |
| `address_unusable` | the source is named by a relative path | nothing, or a correction with the full path |
| `low_signal` | the body is empty or nearly so | a forget, when it is genuinely scaffolding or a stray note |
| `stale` | older than `stale_factor` × its kind's half-life — the multiplier is a parameter of the scan, not a constant | **not** a forget. Old is not wrong; a durable decision stays true for years. Read it and ask whether it still holds |
| `no_provenance` | the episode does not say where it came from | a labelling gap. Worth backfilling, never worth deleting over |
| `isolated` | the episode has no project, or is the only one in each of its projects, so nothing stands before or after it | informational, rarely actionable; a missing project is worth adding |
| `unchecked` | the record was written without being compared with memory: its writer passed `verdict: unchecked`, or the reranker or the search did not answer | a gap in the comparison, not in the record. Read it and decide whether it repeats something memory already holds |
| `repeated_lesson` | a lesson with at least `repeat_threshold` cases (default `3`) recorded against it. It stands in `act_on` | the same lesson keeps being learned again, which means whatever it was meant to guard is not holding. The row is about that thing, not about the record |

**Rows about the carrier bring their own remedy with them**, so for those four the table above
is a summary rather than something to memorise:

```
id             episode-…
source_file    /vault/…/decision.md
address_field  source_path           # which field the address came from
repair         {automatic: …, how: "…"}
```

`repair.automatic` is the one to read first: `true` means the engine does it by itself, `false` —
read `how`.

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

The engine mends by itself: a record without a vector, a moved file, a record whose file came back. What it cannot mend is a file a person has spoilt:

    mcp__<engine>__memory_repair_carriers()     # reads only: which files are no records, and why

Mend the file, and its record comes by itself within a minute.

**When many files are gone at once, the records stay.** `note` in the answers of memory, `files_lost` in `health` and the scan say so. It is a disk that is off or a sync unfinished. Tell a person and touch nothing: once the files are back it is over by itself. `restore_from_files` with `delete_orphans` is the word of a **person** that the files were deleted on purpose. Never say it to make the note go away.
