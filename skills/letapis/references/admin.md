# When the engine misbehaves

Search comes back thin, a file you know is indexed will not surface, memory answers nothing. This
page is the diagnosis you can do from inside a session — what to read, what each reading means,
and where the line is between checking and changing.


## Read before concluding

Every one of these only reads. Run them freely; they cost a call and settle questions that
otherwise turn into guesses.

| Symptom | What to read | What it tells you |
|---|---|---|
| a query returns nothing at all | `list_folders` | whether the material is watched by **this** engine — the most common cause by far. Read `active` too: a switched-off watch looks entirely normal in the list and answers nothing. `not_walked` in the row means the folder has not been read yet, and says why |
| indexing "finished" but results are thin | `get_operation(operation_id)` | it did not finish — the call returns an id and the work continues, `done` and `phase` say where it is — or it ended `partial` or `error`, and `result.error_texts` names what the files failed on |
| something is clearly indexed but never matches by meaning | `get_embedding_stats` | how much of the corpus actually carries vectors. A gap here is exactly this symptom |
| a file sits in a watched folder and never appears | `list_folders` → its `ignore_patterns` | far and away the usual cause, and it is deliberate: whole subtrees are commonly excluded. Check this **before** suspecting the engine |
| specific files never appear and are not ignored | `get_embedding_errors` | every file without a vector, each with its `reason`. `waits_for_the_extractor` needs nothing from you: `error` says what the file waits for. `what_to_do` beside a file names the step only a person can take |
| PDF, Word, Excel, presentation or other documents are not found | `/api/v1/health` → `dependencies.extractor` | whether a program that reads them is connected and works: `off` — none is, `down` or `degraded` — `note` says why. Then `get_embedding_errors` for the files — [corpus](corpus.md) § Documents the engine does not read itself. A Keynote document missing from that list was taken for a key: it is still in iCloud, or is called `master.key` or `production.key`. An Apple document kept as a folder is not read either: save it as a single file |
| a file is not found, and `skip_reasons` counts `sensitive_file` or `leads_to_a_secret` | `list_folders`, then the file's name on disk | its name, or a name the link leads to, is on the list of keys and password files. To have it found, rename it, or put a copy in place of the link — [corpus](corpus.md) § Names of keys and passwords the engine refuses |
| an edit saved minutes ago is still not found | `/api/v1/health` → `dependencies.file_events` | `degraded`: edits do not reach the engine, or some folders are still to be walked. It recovers by itself, usually within minutes and at worst within an hour, so wait and do not restart or reindex. `ok`: look at the folder's `ignore_patterns` and at `get_embedding_errors` instead |
| one file is embedded for hours, or never gets done | `list_folders` → `heavy_files` | a very large file, embedded apart from the others. It starts over at every restart of the engine; `about` says how long it needs, `exclude` holds the call that leaves it out — [corpus](corpus.md) § Long jobs run in the background |
| a pass stands at the same percentage | `list_operations` → `phase` | `waiting_for_embedder` — its calls stand in line for the vector model, behind other work: wait. `embedding` — the model is computing. If neither changes for long, read `dependencies.embeddings` in `/api/v1/health` |
| chunks of a file look duplicated or missing | `stale_check` | files violating the chunk-numbering invariant — and a fresh scan REPAIRS them: it takes the freshness claim off each one, so the next ordinary indexing pass reads that file again instead of skipping it as unchanged. `refresh=True` is itself a background job — collect it by id. The cached answer repairs nothing; it is the previous scan's report |
| the corpus references folders you no longer have | `list_orphaned_folders` | indexed data left behind after a watch was dropped |
| the call graph is empty for a whole folder, or for one kind of file in it | `list_folders` → its `odoo_aware` and `parser` | extraction mode decides what becomes a call edge; the wrong mode for the material yields no structure at all. A C++ project without `parser: "cpp"` reads its `.h` files as C, and the methods written inside classes never reach the graph — [corpus](corpus.md) § How a folder's files are read |
| a saved finding points at nothing | `verify_findings()` | findings whose source anchor no longer resolves; a scope id narrows it, omitting one checks them all |
| something is running and you do not know what | `list_operations` | everything in flight, with kind and progress |
| a call answers `path_not_absolute` | the answer's own `argument` and `value` | the path did not start at a root: a relative path, `~`, or a variable left unexpanded. Nothing was read or changed; write the full path as `list_folders` shows it — [corpus](corpus.md) § Paths are the engine's, not yours |
| a pass ends with files refused as `Parse timeout` or `Parse queue timeout` | `get_operation` → `result.error_texts` | a cut that ran past `indexing.cut_deadline_s`, or waited past `indexing.cut_queue_s` for a free thread. A later pass tries the file again, after `Parse timeout` three times in all on the same content; a few such files point at those files, many at once at a pool held by hung cuts — [corpus](corpus.md) § Long jobs run in the background |

**Read the operation, not the call.** Long jobs — indexing, deep indexing, a refreshing scan —
return an id immediately and do their work afterwards. A session that treats the return as
completion will search a half-built index and conclude the material is not there.

## When it is memory that misbehaves

Episodes have their own failure modes, and they do not look like search failures.

**An empty recall is walked cause by cause in [memory](memory.md) § When recall comes back empty** —
six of them, ordered by likelihood. That list is not repeated here. What belongs on this page is
the repair side of it:

| Symptom | What to do | Why |
|---|---|---|
| episodes exist but nothing is found by meaning | `sync_episodes(path, force=True)` | they need embeddings; older ones may have none, and a sync that ran while the embedding service was down produces exactly this |
| recall answers with material that is not yours | `ena_hygiene_scan`, then read `summary.scanned` | the count settles whether this engine holds your memory or someone else's frontmatter |
| the same fact keeps coming back twice | `ena_find_conflicts(episode_id)` | duplicates accumulate quietly, and the hygiene scan does not detect them |
| something you know was recorded is gone | `ena_list_forgotten(query=…)` | forgotten episodes are hidden from recall, not destroyed; `replaced_by` says whether something superseded it |

**A re-sync is cheap and safe; forgetting is neither.** Regenerating embeddings only rebuilds what
is derived. Removing episodes is a decision about the record, and it belongs with whoever owns it.

## Changing things

Four operations change state, and three of them destroy data that has to be rebuilt. Three also
run in the background — `cleanup_orphaned_files`, `force_reindex` and `remove_folder` hand back an
`operation_id` and go on working after the call returns, so what the corpus answers in between is
neither the old state nor the new one:

| Operation | What it does | Cost of being wrong |
|---|---|---|
| `cancel_operation` | stops a running job at its next safe boundary | none — work already done is kept |
| `cleanup_orphaned_files` | drops records whose files are gone from disk. A forgotten file keeps its record, with its chunks dropped, so it is still forgotten if it comes back under that path (`forgotten_kept` counts them) | recoverable by reindexing, slow |
| `force_reindex` | deletes everything indexed for a folder and rebuilds it. Forgotten files are read again and stay forgotten (`forgotten_kept`) — only a restore brings them back | the folder is unsearchable until it finishes, which on a large corpus is not quick |
| `remove_folder` | removes a folder's data and stops watching it. Refused in its own answer with `deep_index_running`, and nothing removed, while a `deep_index` runs on a path that overlaps the folder; the answer names that operation's id, so remove the folder after it ends | the index is gone; the files on disk are untouched |

**Three things about `cleanup_orphaned_files` are worth knowing before you call it.** Narrowing a
watch and then running it drops the newly-excluded files from the index — the sweep judges against
the folder's CURRENT patterns, not the ones it was indexed under. And a chunk whose parent file
node is gone is still returned by search today, because search groups chunks by `parent_file_path`
without checking that the parent exists; so removing one takes findable content out of answers
rather than tidying bookkeeping.

The third is the one that surprises people. **Every cleanup that runs to the end also brings each
watch's `files_indexed` back in line with what the corpus actually holds**, and says how many
records it corrected in `folders_recounted`. It happens even when nothing was deleted — which is
the only way a folder whose data is already gone ever gets its count corrected. So a folder's
number changing after a cleanup you ran for another reason is the repair, not a second fault.

The cleanup the engine runs on its own after files are deleted reads only that folder and recounts nothing. Each
sweep leaves `cleanup.started` and `cleanup.done` (`path`, `outcome`, `elapsed_s`) in the engine's journal.

**None of these is a diagnostic step.** They are what you do *after* a diagnosis, with the
agreement of whoever owns the corpus — a reindex started to see whether it helps is a reindex
started without knowing what was wrong. If the answer to "why is this happening" is not yet in
hand, the table above is where to keep looking.

**Reindexing is not the cure for a bad query.** By far the most common reason a search disappoints
is the question, not the index: the wrong engine, a register the material does not use, a filter
narrower than intended. Exhaust [search](search.md) before touching the corpus — it is faster and
it is reversible.

## A store answer over the size limit

**HTTP 502, `store_response_too_large`.** The store answered one read with more bytes than the engine
takes in a single read. The body names the read (`op`), the size and the limit, in bytes. The read was
refused, so nothing partial came back, and asking again returns the same refusal. Narrow the request:
a tighter filter, a smaller `limit`, fewer fields. It is not the spilled answer of `answer_too_large`
([research.md](research.md)): that one is a large result the engine stores for you to fetch.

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
