# Episodic memory

What was decided, what happened, and why the current shape of things is the shape it is. Ordinary
search answers about the corpus as it stands now; memory answers about how it got there.

The tools on this page share the prefix `ena_` — **ENA, the engine's Episodic Narrative
Architecture**: the part that stores events as episodes with their provenance and their links to
each other, rather than as documents.


**Which engine holds your memory is a question of fact, not of intent** — and the intuitive answer
is wrong often enough to be worth checking. Episodes grow from folders somebody marked as a source
of them, and inside such a folder creation is inclusive: any indexed markdown with non-empty
frontmatter produces one. Mark a folder of someone else's documentation and that engine
accumulates episodes from *their* frontmatter, about *their* documents — and a few of yours may
have been written there by hand.

The failure this causes is the nasty kind. Ask the wrong engine and you do not get silence: you
get a confident answer, drawn from a corpus that has nothing to do with your work — and on an
engine indexing a large body of someone else's documentation, generated episodes can outnumber
anything of yours by orders of magnitude.

**A recall will not show you that.** It returns a handful because that is the default limit, and a
handful of noise reads like a little noise. The measure of how much is there is `summary.scanned`
from a hygiene scan, run against that engine — one call, and it settles whether this corpus holds
your memory or someone else's frontmatter.

Before trusting a recall, know which engine answered.

## Recalling

```python
mcp__<engine>__ena_get_context(query="what we worked on yesterday")
```

**One call is usually the whole answer.** Reading files or searching code after a recall tends to
return the present, and the question was about the past — they answer different things.

### Narrowing an answer to a period

Episodes can be long. A bare `limit` over a large corpus returns a wall of text, and on a big
enough answer the client spills it to a file where you end up reading blind. A date window is the
natural remedy, and any temporal word in the request — yesterday, last week, back in March — is
one waiting to be written down.

```python
mcp__<engine>__ena_get_context(query="work", date_from="2026-01-04", date_to="2026-01-10")
```

**The answer reports what the window did**, so there is nothing to infer. Alongside the episodes
it carries `date_window`:

```
date_window.applied              True
date_window.date_from            2026-08-12
date_window.date_to              2026-08-13
date_window.returned             3
date_window.undated_not_checked  0
```

`returned` is how many episodes came through the window. `undated_not_checked` is the one number
worth a second look: a date filter can only judge an episode that carries a date, and an episode
takes one from its own frontmatter — an explicit `date`, then a completion date, then a start
date. Episodes written directly rather than derived from a document may carry none of those.
Those are counted here rather than silently dropped, so a non-zero value tells you the window
gave an answer about part of the corpus and named the rest. The count covers every such episode,
including the ones `limit` left out of the answer, so it can be larger than what you see.

### The last time, rather than the closest match

"What happened last time" is a question about recency, and ranking by similarity answers a
different one: the record you want is often not the nearest, and a fresh one can rank far down
behind older records that happen to be closer. `order="t_valid_desc"` puts the newest first.

```python
mcp__<engine>__ena_get_context(order="t_valid_desc", projects=["my-project"], limit=1)
mcp__<engine>__ena_get_context(query="the release pipeline", order="t_valid_desc", limit=3)
```

Without a query the answer is simply the newest records the filters admit. With one, the
candidates are the ones ordinary recall would rank, judged by the same cross-encoder barrier, and
the answer is those the barrier admits, newest first — every candidate is weighed, not only the
nearest few. `min_similarity` sets the floor of the meaning half of the search; the barrier still
decides what is admitted. `projects` and `date_from`/`date_to` narrow either way, and `limit`
applies after ordering. The default, `order="similarity"`, is unchanged.

**A broad query admits a large share of memory,** and then the answer is little more than the
newest records overall. For a topic, use the words that set it apart from its neighbours, or
raise `min_similarity`.

**For what a project did last, name it in `projects`, not in the query.** By meaning, one
project's summary barely differs from another's, so the newest match for such a query is easily
someone else's. The projects axis draws that line exactly; a query is for a topic that meaning can
tell apart.

**Ask for a kind with `kinds`.** `kinds=["lesson"]` returns only lessons, `kinds=["decision",
"milestone"]` those two kinds; the kinds are the ones listed under § Recording an episode. The filter is
applied in the store before `limit` counts, so a subject with many milestones does not push its one
lesson off the page. A kind memory does not know is refused by name rather than answered with an
empty set. Asking for one kind also leaves out the cases of other kinds, so a lesson reached through
a case (`found_by_case`) answers only while the case passes the filter too.

The answer says what the order did:

```
order.by                  t_valid_desc
order.candidates          412
order.undated_not_placed  0
```

`candidates` is how many records the barrier judged. `undated_not_placed` counts admitted records
with no readable date — a newest-first order has no position for them, so they are named here
rather than dropped in silence. Without a query only `by` and `undated_not_placed` appear.

**A date window and a newest-first order answer through the same barrier as ordinary recall.** A
record with no date still competes with the dated ones on meaning and words, and is admitted only
if the cross-encoder admits it.

### The recall settings in the engine's configuration

Ordinary recall finds episodes by meaning and by words, and a cross-encoder scores the merged list.
Three keys under `memory.ena` in the engine's configuration file shape that step:

| Key | Default | What it changes |
|---|---|---|
| `rerank_candidates` | `20` | how many rows of the merged list a recall has the cross-encoder score (the check before a write scores them all). Each row costs about a tenth of a second; the engine never scores fewer than the `limit` you asked for |
| `rerank_confident_threshold` | `0.5` | a match scoring at or above it counts as confident |
| `rerank_uncertain_threshold` | `0.1` | a match scoring below it is rejected; between the two lines it is returned as uncertain, and an answer with no confident match carries `memory_barrier: uncertain` |

These are the operator's settings, not parameters of a call, and the engine reads them at start.
When the reranker does not answer, none of them applies: the answer comes back in merge order
with `memory_barrier: not_measured` ([response](response.md), § What a recall carries).

### Check memory before acting on a plan

A task list says "build X"; memory may say X was reconsidered. Later decisions override earlier
plans, and the plan does not know it.

The order that saves the work is: **recall first, then read the plan, then implement.** The cost
of skipping it is building the thing that was deliberately dropped — and the plan will look
perfectly convincing while you do it.

## When memory and reality disagree

**Reality wins, and recording that is worth the minute it takes.** A stale memory left in place is
not neutral: it gets recalled confidently and reads exactly like a true one.

```python
mcp__<engine>__ena_correct_fact(
    episode_id = "episode-…",          # the record to replace — the only thing that selects it
    new_text   = "the current truth, as a full sentence",
    reason     = "why — evidence, not 'updated'",
)
```

**A correction does not take over the projects of the old record.** Give them again in `context={"projects": ["…"]}`, or the new record is missing from every recall narrowed by `projects`, and the old one is hidden: the fact is lost to that project. `supersede=true` — the old one was true once; left out, it was wrong.

It creates the new episode, forgets the old one, and links them, so the next session inherits
what you learned instead of the claim you had to argue with.

The id comes from `ena_get_context`, from `ena_list_forgotten`, or from a candidates answer.
Called with `old_query` and no `episode_id`, the tool changes nothing and answers
`status: "candidates"`: ids, text, projects, date and similarity, closest first. Pick the record
there and call again with its id. A wrong record can rank above the one you mean, which is why the
choice stays yours.

### What should trigger it

- **Someone corrects you outright** — "we do it differently now", "that stopped being true".
- **Code contradicts memory.** This is the strongest signal: memory says A, the file you just read
  says B. Code wins.
- **A newer document contradicts an older episode** — "using X" against "migrated to Y".
- **Memory contradicts itself** — two episodes of comparable confidence saying opposite things.
  Keep the newer, correct the older.

### What not to correct

- **Opinions.** "We prefer this style" is not falsified by someone momentarily disagreeing.
- **Historical facts.** "That work started in March" is fixed in time and stays as written.
- **Similar but different.** Two episodes about different modules are not in conflict — check what
  each is about before deciding one is wrong.
- **Weak matches.** A candidate with similarity below ~0.75 is something loosely related, not the
  episode you meant. Read it before you pass its id.

### Write the reason for the person who reads it in a year

It becomes part of a permanent audit trail. "updated", "wrong" and "fix" tell that person nothing.

| Instead of | Write |
|---|---|
| `"updated"` | `"the migration completed in March; the old backend is gone"` |
| `"wrong"` | `"verified by reading the storage backend — no code path for it exists"` |
| `"fix"` | `"design reversed after performance testing, see the follow-up doc"` |
| `"user said so"` | `"confirmed in session and matches the current code"` |

The test: could they understand **why** without re-investigating?

### Confirm it landed

After a correction returns `status="corrected"`, recall the topic again. The old episode should
be gone from the result and the new one should come back first. The answer carries `old_id` and
`new_id` if you need to reference the change later.

An unknown id is refused with `not_found`, an id that is already forgotten with
`already_forgotten`; in both cases nothing is written. A candidates answer with an empty list means
nothing in memory matched the query: lower `similarity_threshold`, ask in other words, or accept
that the fact was never recorded and there is nothing to correct.

When the old record has no file of its own, it is forgotten in the store only. The answer then
carries `carrier_marked: false` and says so, and `ena_restore_fact` cannot bring that record back.

## Forgetting without replacing

Correction always creates a replacement. When something is no longer relevant and there is
**nothing to put in its place**, forget it instead.

```
correct_fact:  name old by id → create new → forget old → link them
forget_fact:   name old by id → forget it. Nothing else.
restore_fact:  name a forgotten record by id → its file first, then the store.
```

```python
mcp__<engine>__ena_forget_fact(
    episode_id = "episode-…",
    reason     = "rolled back entirely — the design changed, there is no replacement",
)
mcp__<engine>__ena_restore_fact(episode_id="episode-…")
```

Reach for it when an engagement ended, an approach was reverted with nothing taking its place, or
something was recorded by mistake. A second call on the same episode is refused with
`already_forgotten`, nothing changes, and the original reason stays as it was.

**A query never retires anything.** Called with `query` and no `episode_id`, `ena_forget_fact`
forgets nothing and answers with candidates, exactly as `ena_correct_fact` does. Surface the
candidate, get a go, then call again with its id.

**A record forgotten by mistake comes back** with `ena_restore_fact`: the mark comes off its file
first, then off the store, so the record stays in recall after a rebuild from files. It refuses,
with nothing changed, an unknown id (`not_found`), a record that is not forgotten
(`not_forgotten`), and a record with no file left (`no_carrier`): brought back in the store alone,
it would be forgotten again by the next rebuild. Forgetting such a record still works, in the store
only, and the answer then carries `carrier_marked: false` and says that it cannot be restored.

## The audit trail

Forgotten episodes are hidden from recall but not destroyed, and `ena_list_forgotten` is the only
way to see them.

> **Do not confuse it with `list_forgotten_documents`.** The names are nearly identical and the
> behaviour is opposite: this one searches forgotten **episodes** by meaning; that one lists
> retired **documents** and matches substrings of path and title only. Reaching for the wrong one
> returns an empty result that reads like "nothing was forgotten".

```python
mcp__<engine>__ena_list_forgotten(query="storage backend")   # semantic search through forgotten only
mcp__<engine>__ena_list_forgotten(limit=20)                  # most recently forgotten first
```

Each entry carries what it was, when it was forgotten and why, when it was originally recorded,
and — the useful field — **`replaced_by`**:

| `replaced_by` | What it means |
|---|---|
| `null` | forgotten outright; nothing took its place |
| `{id, event, …}` | superseded, and `id` is the episode that replaced it |

That is what answers "what did we used to think" and "why did this change" in one call: the
forgotten claim, the reason, and the thing that replaced it.

If something was forgotten by mistake, find it here and bring it back by its id with `ena_restore_fact`.

## Recording an episode

```python
added = mcp__<engine>__ena_add_episode(
    event      = "what happened, in a sentence or several",
    kind       = "decision",
    provenance = "observed",     # one word of four: user_confirmed · observed · inferred · generated
    context    = {"projects": ["<project>"]},
)
```

**A lesson is its own kind: `kind = "lesson"`, with its `lesson` line.** The kinds are `lesson` ·
`decision` · `milestone` · `insight` · `boundary` · `conversation`. What you learned and want the next
session not to repeat goes under `lesson`, not under `insight`: a `lesson` record without its `lesson` line
is refused with `code: lesson_line_required` and nothing is written, and the door compares that line with the lessons memory holds (next
section). `insight` stays for plain facts and understanding.

**Name the provenance when you write the episode, by one of its four words.** `user_confirmed` — a
person said so; `observed` — you saw it; `inferred` — it is your conclusion; `generated` — a program
made it. Left out, it is `observed`, so a conclusion of your own has to be named `inferred`. How you
know it — the file, the command, the person — goes into the text of the event: any other word in
`provenance` is refused or read as `observed`. The call also takes `significance` and `confidence`
when you have grounds to set them, and `context` for structured extras.

**Name a document in the text of the event, not in `context.source_file`.** When the engine reads that document again, it lays the
document's title over your words, and the record is no longer found by them.

**Provenance can rise on a re-read and never falls.** An episode that came from a document has its
provenance derived from what kind of document it is, and that derivation runs again every time the
file is re-indexed — so left alone it would decay, and an episode deliberately recorded as
`observed` would come back `inferred` for no reason beyond having been read from disk a second
time. The engine keeps the stronger of the two instead. The ranking is `user_confirmed` >
`observed` > `inferred` > `generated`, and the confidence attached to each follows it — 1.0, 0.7,
0.5, 0.3. Raising still happens, because a file may genuinely carry a stronger claim than the
stored episode does. What you read on an episode is therefore the best-grounded claim anyone has
made about it, not the most recent one.

### The door compares before it writes

Before an episode is written, memory is searched the way recall searches it, and the records it
holds that are near-certainly close come back in the answer under `similar` (`id`, `event`,
`rerank_score`, `source_file`). A record without a `lesson` is written whatever `similar` holds;
it is there so you can say whether yours is another case of one of them.

**Give the lesson as its own line.** `lesson` takes what was learned, in one sentence. It is kept
beside the record as a short record of its own (the answer names it in `lesson_line`), recall finds
the lesson by it, and it is not listed as an episode in newest-first lists, conflict checks or the
hygiene scan. The door compares that line with the lesson lines memory already holds, and here it
**stops**: if close lessons are found and no `verdict` was given, **nothing is written**. The answer
is

```
status    decide
code      similar_lessons
lessons   [{id, event, rerank_score, source_file, lesson}, …]
```

Memory cannot tell the same lesson from the same subject, so you decide and write again with one of
four verdicts:

| `verdict` | Say it when | What is written |
|---|---|---|
| `repeat:<id>` | it is the same lesson again | a case linked to that lesson, counted on it |
| `extend:<id>` | it is another case of that lesson | the same, with your own words kept as the case, so recall finds the lesson by them |
| `new` | it is a different lesson | the record, with `differs_from` and `difference` stored in it. Beside close lessons, an empty `difference` is refused with `code: difference_required`, and nothing is written |
| `unchecked` | you cannot compare | the record, with `reason` (required) stored in it |

An unknown verdict is refused, and so is `repeat` or `extend` naming an id that is not a live
episode; nothing is written either time. A recall that matches a case answers with the lesson
itself, carrying `found_by_case`, when the lesson passes the same `projects` and date window.

**`checked` says whether the comparison happened.** It is in the answer and in the record, and it
is `false` when the reranker or the search did not answer, and when the reranker judged only some of the
candidates; the record is then written anyway, with `check_reason`, which names the comparison that was not
complete (`reranker_incomplete: record`, `lesson` or both). A hygiene scan counts the records written `unchecked` or with `checked: false`, and
with `with_graph=True` it flags a lesson that has collected many cases ([hygiene](hygiene.md)).

**Hidden folders.** Recall, the timeline, conflicts, the list of the forgotten and the other memory tools keep
records of hidden folders out unless the call names the folder in `reveal`. When close records lie in such folders,
`ena_add_episode` answers `similar_hidden`: at least how many.

**When the store does not answer.** `ena_add_episode` may answer `status: error` with `file` and the words that
the record's file is written. Do not call again: the engine finishes it by itself, after a restart too.

Then, before you trust it as new, check whether it already exists:

```python
conflicts = mcp__<engine>__ena_find_conflicts(
    episode_id = added["episode"]["id"],
    threshold  = 0.85,
)
# non-empty → is this a refinement of that episode, or a replacement? Decide, do not add both.
```

### Episodes also appear on their own

Indexed markdown creates them automatically from frontmatter — but only where a folder was marked
as a source of episodes. **Two gates, and both must be open:** the folder carries `episodes=True`
(see [corpus](corpus.md) § Whether a folder grows memory, where the default is off), and the file
has non-empty frontmatter. Inside a marked folder the second gate is inclusive: **any markdown file
with non-empty frontmatter produces an episode** — a general one if nothing more specific matched.

| Frontmatter | Episode kind |
|---|---|
| `type: decision` | decision |
| `type: status` | milestone |
| `status: completed` | milestone |
| `status: active` | milestone |
| `importance: high` | insight |

**To opt one document out of a marked folder, put `episode: false` in its frontmatter.** The flag
lives in the *file* and is re-read on every index, so it survives a full rebuild. It governs what
happens next: the document has no episode from then on, and one it produced earlier is no longer recalled.

**To withdraw the episode a document already produced, add `episode_retracted` to the same
frontmatter:**

```yaml
---
type: decision
episode_retracted: 2026-08-12
episode_retracted_reason: superseded by the new contract
---
```

The record stops being recalled, and — because the retraction is part of the document — it stays
withdrawn through a reindex and through a rebuild of the database from files. The reason is
optional and is kept with the record.

`episode: false` alone is enough for a document that should never be remembered. `episode_retracted` is for one that was a true record and is so no more: it keeps the reason, and the record stands in `ena_list_forgotten`. Taking either out of the frontmatter brings the record back — the document decides, and it may change its mind.

### An episode remembers which file it came from

A generated episode is keyed to the path of the document that produced it, and two consequences of
that are worth expecting before you meet them.

**Indexing the same document again updates its episode rather than adding another.** The episode
is found by its file and rewritten in place — title, excerpt, tags, projects and its embedding —
so re-indexing a folder, however many times, does not multiply what is remembered about it.

**A document that leaves the disk takes its episode with it.** Delete or rename one, and the
episode for the old path goes as the change is noticed, rather than waiting for someone to run a
sync. A move is a delete of the old path plus a write of the new one, so what you are left with is
one episode at the new address instead of a twin at the old. Saving a file in place is not a
removal even when the editor implements it as a delete and a rewrite — that case is recognised and
the episode survives it.

The reach of this is the watcher's: it holds for changes made while the engine is running and
watching the folder. A reorganisation done while it was not is exactly what `sync_episodes` and a
hygiene scan are for.

### Frontmatter that makes recall work

```yaml
---
status: active
type: stage
project: <the work this belongs to>   # groups episodes; without it recall cannot cluster them
started_date: 2026-01-21              # lets date-range queries find work in progress
---
```

On completion, `status: completed` plus a `completed_date` — the engine fills that one in if it is
missing.

**Which date the filter uses**, in order: an explicit `date`, then `completed_date`, then
`started_date`, and file modification time only as a last resort. Recording a start date is what
makes active work findable by date rather than only after it finishes — and an episode carrying
none of these cannot be reached by a date window at all, which is the usual reason a window
appears to do nothing.

### Keep episodes short

An episode is a record of what happened and what follows from it, not a report of the work. The
detail already lives in the documents it points to. A few lines is right; when it will not fit,
that is usually two episodes rather than one long one.

Oversized episodes hurt twice — as noise in memory, and as a wall of text on recall.

## Following the thread

Episodes of the same project stand in a line by date, and you can page along it in either direction
from any point:

```python
mcp__<engine>__ena_walk_timeline(episode_id="episode-xxx", direction="backward", k=5)   # or "forward"
```

`ena_get_context(include_causal=true)` returns a short window of the same line beside the best matches,
with a count of what lies beyond it.

**These are neighbours in time, not causes.** The line is worked out from the dates when you ask, so an
episode recorded late stands where its date puts it, and a forgotten one is not in it. An episode with
no project or no readable date has no neighbours. `k` is capped at 1000. A page that cannot be served
whole is refused, and the message names the limit; in `include_causal` such a window is listed as
omitted, with the reason.

## When recall comes back empty

**"No confirmed memories found" while the documents clearly exist** has six causes worth walking
in this order — the first two are the cheapest to check and the easiest to overlook:

1. **You asked an engine that holds no episodes.** With several registered this is the most common
   cause by far, and the emptiest-looking one: the answer is correct for the corpus you asked, and
   says nothing about what another engine knows.
2. **The folder was never marked as a source of episodes.** The documents are indexed and
   searchable, and none of them was ever remembered — the default is off. `list_folders` reports
   the flag per watch; [corpus](corpus.md) § Whether a folder grows memory is how it gets set.
3. **The episodes have no embeddings** — they cannot be found by meaning without them. Re-sync
   with `sync_episodes(path, force=True)`, and check the embedding service was actually up while
   it ran.
4. **The sync path was wrong.** It must be a path the engine watches — take it from
   `list_folders`, not from wherever the files feel like they live.
5. **The frontmatter does not trigger.** `type` must be one of the values in the table above, and
   `project` must be present for grouping.
6. **The query does not match the content.** Episodes are found by meaning like everything else;
   broaden it, or name the project.

**`sync_episodes` counts scanned files and created episodes separately, and the pair tells you
which of these you have.** Zero files means the path is not in the index at all — check
`list_folders` and use the exact folder it reports. Files scanned but nothing created means the
gate closed further in: an unmarked folder skips every file it reads, and so does frontmatter that
does not trigger.
