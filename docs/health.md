# The health endpoint

`GET /api/v1/health` answers what the running process knows about itself. The panel polls it every
five seconds, and it is the first thing to read when something looks wrong. The path needs the
prefix: `/health` without `/api/v1` answers `404`. `/api/v1/ping` is the cheap liveness check that
never touches the store.

Only the store probe behind `status` is measured on the call. Every other field is a value the process
already holds, and cached figures carry their age.

## The top-level fields

| Field | What it answers |
|---|---|
| `status` | `ok` or `degraded` — and it is about the STORE only: the result of the single store probe this call makes |
| `service` | `letapis-core` — tells the panel the payload is an engine's answer and not the generic `2xx` of some other service |
| `version` | the version this process started as — never re-read from disk, so a binary swapped under a running engine does not change what the engine says about itself |
| `update` | the in-memory snapshot of whether a newer release exists: `latest`, `available`, `checked_at`, `channel` (`never` / `ok` / `error`) and `note`. A snapshot, never a fetch on this call; [updating.md](updating.md) explains each state |
| `dependencies` | what the engine leans on and how each is doing — the rows below |
| `gap` | the embedding gap of the corpus: how many files have no vector, and why — the block below |
| `steps` | what the engine is working on right now, each step beside the time such a step usually takes — the block below |
| `loop` | how often the engine's event loop has stalled since start — the block below |
| `folders` | whether the list of watched folders, `watches.json`, could be read: `state` is `ok` or `unreadable`, and `note` then names the file, the cause and what to do. While it is `unreadable` the engine deletes nothing by that list and does not write over it |

`status` being `degraded` does not empty the answer. `service`, `version`, `update`, `gap` and `steps` are
process facts and stay present while the store is down, so a live engine is never reported as
unidentified.

## The `dependencies` rows

| Row | What it says |
|---|---|
| `storage` | the store this engine leans on: `state`, plus `qdrant_version`, `qdrant_commit`, `transport` (`grpc` / `rest`) and `port`. `unknown` instead of a version means the store did not answer near start, and the engine does not guess |
| `reranker` | `state` from the last outcome the engine saw, not from a config switch: `off` when configured out, `unknown` until a call has been made (the `note` then counts documents left unscored if the engine declined to send), `ok` while the last call answered — naming unscored documents if some remained — and `degraded` with the last error after a failure |
| `embeddings` | the embedder's own ledger, the row below |
| `extractor` | the program that reads documents for the engine, when one is connected: [its own row](#the-extractor-row) |
| `file_events` | whether edits on the disk reach the engine by themselves: [its own row](#the-file_events-row) |

### The `embeddings` row

The row reads from the calls that actually reached the model, and carries their numbers:

| Field | What it is |
|---|---|
| `state` | `unknown` until the model has answered or refused once · `ok` while its last word was an answer · `degraded` after one or two refusals in a row · `down` after three |
| `note` | the last refusal's message, when there was one |
| `failure` | which kind of failure has been going in a row, named by what the model's answer said. It appears once `down_after` (three) refusals of ONE kind follow each other with no answer between, and is `null` while they mix: `errors` (it answered that it could not compute — 500, 502 or 504) · `retry_later` (503, `Loading model` among them, 429, 408, 425 — the server is alive and asks to come back) · `no_answer` (nothing came back: the lane or HTTP deadline ran out, or the connection dropped) · `null` (no such row of refusals). The key stands in the row always, `null` included: an embedder that is `off`, never wired, or reports no liveness signal carries it as `null` too |
| `backlog_chunks` | how many chunks are owed a vector right now |
| `lanes` | the three lanes (`query`, `live`, `bulk`), each with its `depth` (calls it holds, queued and in flight) and its `limit` (the queue ceiling) |
| `refused` | refusals counted per reason |
| `last_refusal` | the refusal itself, named: `kind`, `detail`, `ago_s`, and `status` — the HTTP code the refusal came with, `null` when no answer arrived |
| `last_answer_ago_s` · `avg_call_s` | how long ago the model last answered, and how long its calls took on average |

A disabled embedder answers `off`, and one not connected to the process `unknown`.

Decide by `failure`, not by `state` alone: `down` covers both an embedder that answers with errors and
one that stopped answering. `down` with `null` means the refusals changed kind; do not restart on that.
`last_refusal.status` carries the code the LAST answer came with, not the code of the kind `failure`
names: `null` for a deadline or a dropped connection, and a number even when `failure` is `null`.

`failure` is non-`null` only when `state` is `down`. What to do: `ok` or `unknown` — nothing to do; `off` — check the configuration; `degraded` — wait,
the row has not reached the threshold; `down` with `null` — wait and read `refused`, no single kind
ran long enough; `down errors` — restarting is worth trying; `down retry_later` — wait, a restart
only delays readiness; `down no_answer` — restart only if your own check of the process says it is
not answering (the port refuses connections, or its `/health` does not answer), and otherwise wait:
a slow server under indexation looks exactly like a hung one.

### The `extractor` row

The extractor is a separate program that reads what the engine does not: spreadsheets,
presentations, LibreOffice and Apple documents, PDFs with pictures or empty pages; scans only with its
optional reader for them.
It is connected with `reading.url`; without that setting the row says `off` and
nothing here concerns you.

| `state` | When |
|---|---|
| `off` | `reading.url` is not set |
| `unknown` | it has not answered yet, or its answer could not be read |
| `ok` | it answers, and every format it names has a working reader. A `note` may still name a reader it does without |
| `degraded` | it answers and cannot do all of its work: its disk is full, its reading process does not run, or a format has no working reader. `note` says which |
| `down` | it does not answer; `note` carries the error |

| Field | What it is |
|---|---|
| `readers` | what it reads now: `name`, `extensions`, `version` of each reader |
| `unavailable_readers` | readers that do not work: `name`, `reason`, `extensions`. An empty `extensions` means no format is lost by it |
| `waiting` | files not read yet, counted by reason: `{"to_be_sent": 12}` |
| `out_of_reach` | files that wait and will not be sent: the folder's rules no longer take them, the folder hides `.letapis/`, where the text would go, or the file is gone from the disk |
| `sent` | files the extractor has and has not answered for |
| `oldest_sent_s` | how long ago the oldest of those was sent, in seconds; `null` when there is none |

The fields after `note` are absent when the state is `off`. The common reasons in `waiting`:

| Reason | What it waits for |
|---|---|
| `to_be_sent` | its turn, or the extractor to answer |
| `unserved_extension`, `ext`, `reader_unavailable` | a working reader for this format |
| `needs_runtime_unavailable`, `no_room_for_it`, `read_failed`, `landing_failed`, `task_lost`, `cancelled`, `not_found`, `record_unreadable` | something around the file. The engine tries again by itself, after a pause that grows to an hour |
| `crash`, `timeout` and any other | the file itself was the trouble. It is tried again after a pause that grows to a day, and at once when the file or its reader changes |

A file refused for good — damaged, too big, no text on any page — does not wait. It is counted as
`parse_failed`, its `error` begins with `not_read:`, and it is taken again when the file or its reader
changes.

`sent` standing above zero with a growing `oldest_sent_s` means the extractor took a file and is
silent about it: look at the extractor. `get_embedding_errors` names the files one by one.

### The `file_events` row

The operating system tells the engine about every edit. Once a minute the engine writes a small file of its
own and checks that the event arrives. When it does not, the engine opens a new subscription and walks the
folders for what was missed. Wait, and do not restart or reindex: a missed edit is usually found within a few
minutes. While the event service of the system does not answer, the folders are walked less and less often, down
to once an hour, and edits are found with that delay. The engine keeps asking for a subscription all that time, and
gets it within about five minutes after the system starts giving them again.

| `state` | When |
|---|---|
| `ok` | events arrive, and no folder is owed a walk |
| `degraded` | events do not arrive, for every folder or for some of them, or they do again and some folders are still to be walked. `note` says which of these it is, for how many folders, and the reason the system gave for refusing a subscription |
| `unknown` | not checked yet, no folder is watched, the check cannot be made, or its file was written and the event did not come; `note` says why |

| Field | What it is |
|---|---|
| `since` | since when the events have not arrived; `null` in every other case, and also when a subscription does not open at all |
| `checked_at` | when the last check was made |

The top-level `status` does not depend on this row. If the row says `ok` and a file is still not found, look at
the folder's `ignore_patterns` and at `get_embedding_errors`.

The check covers this machine only. An edit made from another computer on a network drive may bring no event
while the row says `ok`.

## The `gap` block

How many files have no vector, and why each of them has none. It is a snapshot for the same reason
`update` is: computing the breakdown costs `1 + N` store counts, where `N` is the size of the gap,
and a background loop fills it every fifteen minutes.

| Field | What it is |
|---|---|
| `channel` | `never` (not measured yet, no numbers at all) · `ok` (measured) · `error` (could not measure; the last good numbers and their stamp stay put — a failure is not a measurement, so no fresh time is stamped) |
| `measured_at` · `age_seconds` | when the numbers were taken, and how old they are. The age is computed by the answering side, so a clock skew between machines cannot fake it |
| `total` | how many files have no vector |
| `reasons` | the count per reason, the classes below. Every class is present even at zero: an absent row reads as "no such class", while a zero is a measurement |
| `complete` · `note` | `false` plus a note like `classified 120 of 340` when the breakdown covers only part of the gap |

### The reason classes

Each file with no vector falls into exactly one class, chosen in this order — after a file that waits
for the extractor, a recorded error outranks an inferred state, and what the store holds outranks what a record claims about itself:

| Reason | The file |
|---|---|
| `waits_for_the_extractor` | the extractor has not read it yet; the engine sends it by itself. A document it has read is not counted: its text is a file of its own |
| `failed` | a recorded embedding error: a call was attempted and the model refused it |
| `parse_failed` | a recorded parse error: the file could not be read into text |
| `never_attempted` | chunk rows exist in the store; nothing has asked to embed them |
| `not_parsed` | the content is binary — no text to embed was ever expected |
| `chunks_lost` | the record claims chunks, but the store holds none: the document was lost after the claim |
| `no_chunks` | nothing produced chunks and nothing failed |

The block refreshes every fifteen minutes, and also when the `embeddings` row changes state.

## The `steps` block

What the engine is doing at this moment, and whether it is taking longer than it usually does. It
is held in memory and sets no limit: it stops nothing.

| Field | What it is |
|---|---|
| `running_total` | how many steps have begun and not ended |
| `running` | the longest-running ten of them, oldest first; the rest are only counted in `running_total` |

Each entry of `running` says:

| Field | What it is |
|---|---|
| `kind` | what sort of step: `cut` (a file being read and cut into chunks), `model` (a call to the embedding model), `store` (a call to the vector store), `rerank` (a call to the reranker) |
| `label` | what the step is working on: a file name without its folder for `cut`, the lane for `model`, the operation for `store`, the model for `rerank` |
| `key` | the group the step is compared within. For `cut` it is the handler and the size class of the file, such as `pdf/<=8MB`, and stays `null` until the engine has chosen the handler |
| `running_s` | how long this step has been running |
| `usual_s` | the median of the last 32 steps with the same key that ended well, or `null` |
| `samples` | how many such steps the median stands on |

`usual_s` stays `null` until five steps of that key have ended well, and a step that failed is never
counted toward it. Read the pair together: a `running_s` far above `usual_s` is a step that is slow
today, and a `running_s` with no `usual_s` has nothing to be compared with yet. An empty `running`
means the engine is idle, not that the block is broken. The numbers start from zero when the engine
starts.

A single slow step is not a fault by itself. A cut that outlives `indexing.cut_deadline_s` is refused
with `Parse timeout` and leaves the list; a call that waited longer than `indexing.cut_queue_s` for a
free thread is refused with `Parse queue timeout`. Both show among the errors of the indexing pass
(`result.errored` and `result.error_texts` of the operation), and a later pass tries the file again:
after `Parse timeout`, three attempts in all on the same content.

## The `loop` block

How often the engine's event loop stood still since the process started: the loop answers every
request, so a stand-still shows as a pause in every answer at once. The count comes from the same
watch that writes the `loop.stalled` line (threshold `server.loop_stall_seconds`), and unlike that
line it stays on `/health` after the journal is rotated.

| Field | What it is |
|---|---|
| `enabled` | `false` when the watch is off (`server.loop_stall_seconds: 0`); the other fields then read zero, not a clean bill |
| `stalls_total` | how many stand-stills the watch has seen |
| `worst_late_s` · `last_late_s` | how late the loop was in the worst stand-still, and in the last one, in seconds |
| `last_at` | when the last one happened, a Unix time, `null` if none |

The stack the loop stood in is in the engine's own journal, `<data_dir>/logs/engine.log`: the engine writes it
there, one file a day, and keeps `server.log_rotation_backup_count` days (7 by default).
The counters start from zero when the engine starts.

The same watch writes `loop.gc_pause` to the journal (`generation`, `took_s`) when a garbage collection takes
longer than 0.5 s.

