# When the engine misbehaves

Search comes back thin, a file you know is indexed will not surface, memory answers nothing. This
page is the diagnosis you can do from inside a session — what to read, what each reading means,
and where the line is between checking and changing.


## Read before concluding

Every one of these only reads. Run them freely; they cost a call and settle questions that
otherwise turn into guesses.

| Symptom | What to read | What it tells you |
|---|---|---|
| a query returns nothing at all | `list_folders` | whether the material is watched by **this** engine — the most common cause by far. `active: false` is another trouble: the folder answers, but its edits are not heard. `not_walked` in the row means the folder is not walked any more, and says why |
| indexing "finished" but results are thin | `get_operation(operation_id)` | it did not finish — the call returns an id and the work continues, `done` and `phase` say where it is — or it ended `partial` or `error`, and `result.error_texts` names what the files failed on |
| something is clearly indexed but never matches by meaning | `get_embedding_stats` | how much of the corpus actually carries vectors. A gap here is exactly this symptom |
| a file sits in a watched folder and never appears | `list_folders` → its `ignore_patterns` | far and away the usual cause, and it is deliberate: whole subtrees are commonly excluded. Check this **before** suspecting the engine |
| specific files never appear and are not ignored | `get_embedding_errors` | every file without a vector for its present text, each with its `reason`. `waits_for_the_extractor` needs nothing from you: `error` says what the file waits for. `next_try` — when the engine tries again by itself; without it a refused file waits until it is changed |
| PDF, Word, Excel, presentation or other documents are not found | `/api/v1/health` → `dependencies.extractor` | whether a program that reads them is connected and works: `off` — none is, `down` or `degraded` — `note` says why; `waiting` counts the documents that wait. Then `get_embedding_errors` for the files — [corpus](corpus.md) § Documents the engine does not read itself. A Keynote document that is not named there was taken for a key: it is still in iCloud, or is called `master.key` or `production.key` |
| one file is not found, and nothing names it | `folder_rules(path, file)` | `shut_by` is the line that shuts it and its layer. `sensitive_filenames`, `sensitive_name_shapes`, `secret_places`, `agent_settings` are the lists of keys and passwords, and no rule of a folder opens those — [corpus](corpus.md) § Names of keys and passwords the engine refuses |
| an edit saved minutes ago is still not found | `/api/v1/health` → `dependencies.file_events` | `degraded`: edits do not reach the engine, or some folders are still to be walked. It recovers by itself, usually within minutes and at worst within an hour, so wait and do not restart or reindex. `ok`: look at the folder's `ignore_patterns` and at `get_embedding_errors` instead |
| one file is embedded for hours, or never gets done | `list_folders` → `heavy_files` | a very large file, embedded apart from the others. It starts over at every restart of the engine; `about` says how long it needs, `exclude` holds the call that leaves it out — [corpus](corpus.md) § Long jobs run in the background |
| a pass stands at the same percentage | `list_operations` → `phase` | `waiting_for_embedder` — its calls stand in line for the vector model, behind other work: wait. `embedding` — the model is computing. If neither changes for long, read `dependencies.embeddings` in `/api/v1/health` |
| chunks of a file look duplicated or missing | `stale_check` | files with a hole: `gap` — pieces are lost, `dup` — a piece lies twice, `strange` — pieces of another version lie beside. The engine looks by itself every six hours and reads what it finds again at once; `refresh=True` looks now, as a background job — collect it by id. `claims_unreachable` names what could not be mended |
| the corpus references folders you no longer have | `list_orphaned_folders` | indexed data left behind after a watch was dropped |
| the call graph is empty for a whole folder, or for one kind of file in it | `list_folders` → its `parser` | extraction mode decides what becomes a call edge; the wrong mode for the material yields no structure at all. A C++ project without `parser: "cpp"` reads its `.h` files as C, and the methods written inside classes never reach the graph — [corpus](corpus.md) § How a folder's files are read |
| something is running and you do not know what | `list_operations` | everything in flight, with kind and progress |
| a call answers `path_not_absolute` | the answer's own `message` | the path did not start at a root: a relative path, `~`, or a variable left unexpanded. Nothing was read or changed; write the full path as `list_folders` shows it — [corpus](corpus.md) § Paths are the engine's, not yours |
| a pass names files whose cut «did not finish in …» | `get_operation` → `result.error_texts` | a cut that ran past `indexing.cut_deadline_s` of the engine's `config.yaml`. A later pass tries the file again, three times in all on the same content — [corpus](corpus.md) § Long jobs run in the background |

Without an extractor new documents are named as waiting: `get_embedding_errors`, `waits_for_the_extractor`, and `waiting` in `dependencies.extractor`, before it has answered for the first time too.

**Read the operation, not the call.** Long jobs — indexing, removing a folder, a refreshing scan —
return an id immediately and do their work afterwards. A session that treats the return as
completion will search a half-built index and conclude the material is not there.

## When it is memory that misbehaves

Episodes have their own failure modes, and they do not look like search failures.

**An empty recall is walked cause by cause in [memory](memory.md) § When recall comes back empty** —
six of them, ordered by likelihood. That list is not repeated here. What belongs on this page is
the repair side of it:

| Symptom | What to do | Why |
|---|---|---|
| episodes exist but nothing is found by meaning | `/api/v1/health` → `dependencies.embeddings` | the model of vectors was silent. The records are found by their words meanwhile, and the engine counts the vectors by itself when the model is back |
| recall answers with material that is not yours | `ena_hygiene_scan`, then read `summary.scanned` | the count settles whether this engine holds your memory or someone else's frontmatter |
| the same fact keeps coming back twice | `ena_find_conflicts(episode_id)` | duplicates accumulate quietly, and the hygiene scan does not detect them |
| something you know was recorded is gone | `ena_list_forgotten(query=…)` | forgotten episodes are hidden from recall, not destroyed; `replaced_by` says whether something superseded it |

**Nothing here asks for a re-sync, and forgetting is not a repair.** What is derived the engine rebuilds by itself.
Removing episodes is a decision about the record, and it belongs with whoever owns it.

## Changing things

Four operations change state. `remove_folder` and `cleanup_orphaned_files` take records out; `force_reindex` deletes nothing. These three run in the background and hand back an `operation_id`:

| Operation | What it does | Cost of being wrong |
|---|---|---|
| `cancel_operation` | stops a running job at its next safe boundary | none — work already done is kept |
| `cleanup_orphaned_files` | drops records nothing answers for: files gone from disk (`orphaned`), files their folder does not take any more (`ignored`), records of no folder (`unowned`), pieces without a file (`orphan_chunks`). The engine does the first two by itself. A folder whose disk does not answer keeps its records and is named in `folders_unreachable` | recoverable by indexing again, slow |
| `force_reindex` | reads every file of a folder anew. The folder answers all that while by its former text, and nothing is deleted. Forgotten files stay forgotten | hours of the model on a large folder |
| `remove_folder` | takes a folder off: it is in no answer at once, and its records leave in the background | the index is gone; the files on disk are untouched |

**`cleanup_orphaned_files` judges by the folder's present rules**, not by those it was indexed under: after you narrow a watch, the files it no longer takes leave the index. The next walk does the same without a call.

**None of these is a diagnostic step.** They are what you do *after* a diagnosis, with the
agreement of whoever owns the corpus — a reindex started to see whether it helps is a reindex
started without knowing what was wrong. If the answer to "why is this happening" is not yet in
hand, the table above is where to keep looking.

**Reindexing is not the cure for a bad query.** By far the most common reason a search disappoints
is the question, not the index: the wrong engine, a register the material does not use, a filter
narrower than intended. Exhaust [search](search.md) before touching the corpus — it is faster and
it is reversible.


## The engine's tools have left the list

**Behind an HTTP MCP server, an outage can take that engine's tools out of your list.** The server
coming back does not put them back by itself — a call does. Call `mcp__<engine>__search` directly,
not through the host's tool lookup: the first call that reaches the server reconnects, and the
other tools return with it. A refused call means the server is still down, not that this session
has no engine. Neither `/mcp` nor a restart of the session is needed.

This was seen with Claude Code, where `search` is loaded up front and so stayed callable while the
deferred tools were gone. Another host, or a setup that defers `search` too, may behave
differently.

## Two failures that look like engine faults and are not

**A watched clone that nobody pulls.** The engine answers from the state the files had when they
arrived. Everything looks healthy — the index is current *for those files* — while the source has
moved on. Nothing in the answer says so; `git_status` on the folder does. See [corpus](corpus.md).

**An engine answering from the wrong corpus.** With more than one engine registered, a query sent
to the wrong one returns a confident answer built from unrelated material. That is not a fault to
diagnose, it is an address to check — [SKILL.md](../SKILL.md) § Addressing an engine.
