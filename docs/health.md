# The health endpoint

`GET /api/v1/health` answers what the running engine knows about itself. The panel reads it every five
seconds, and it is the first place to look when something seems wrong. The path needs its prefix: `/health`
without `/api/v1` answers `404`. `/api/v1/ping` is the cheap check that the process is alive and does not
touch the database.

Only the database probe behind `status` is measured on the call. Everything else is a value the engine
already holds.

When the settings ask for a key, a caller that has none gets a smaller answer: `status`, `service`,
`version`, the state of each dependency and the `update` line. With no key set, the answer is whole.

## The top-level fields

| Field | What it answers |
|---|---|
| `status` | `ok` or `degraded`. It is `degraded` when the database does not answer, the list of folders could not be read or a round has fallen: look at the rows `storage`, `folder_list` and `rounds` |
| `service` | `letapis-core` — tells the panel this is an engine's answer and not the `2xx` of some other service |
| `version` | the version this process started as; a binary swapped under a running engine does not change it |
| `update` | whether a newer release exists: `latest`, `available`, `checked_at`, `channel` (`never` / `ok` / `error`) and `note`. A snapshot, never a lookup on this call — [updating.md](updating.md) |
| `dependencies` | what the engine leans on and how each is doing — the rows below |
| `gap` | `total`: how many files have no vector. `note` appears when the count could not be made |
| `loop` | how often the engine's event loop stood still since it started — the block below |
| `search` | what searching has cost so far: `answers` (how many) and the times in seconds — `p50_s` is the time half of the answers took at most, `p95_s` the one 95 of 100 did. Both `null` with no answers yet |
| `moved` | what came over from the engine that was here before, and what did not — the block below |

`degraded` does not empty the answer: the fields above stay while the database is down, so a live engine is
never reported as unidentified.

## The `dependencies` rows

| Row | What it says |
|---|---|
| `storage` | the database: `state`, `files` (how many files it holds), `qdrant_version`, `transport` (`grpc` / `rest`) and `port` |
| `folder_list` | the list of watched folders could be read: `state` and `folders`, plus `partial` when some of them did not answer |
| `embeddings` | the model that turns text into vectors — the row below |
| `reranker` | the model that re-orders results: `state`, `off` when the settings name none, and `note` when there is something to say |
| `extractor` | the program that reads documents the engine does not read itself — the row below |
| `file_events` | whether edits on the disk reach the engine by themselves — the row below |
| `rounds` | the rounds that keep the index up to date: `state` and `fallen`, the ones that stopped. A fallen round makes `status` `degraded`, and only a new start brings it back |

A row of a module you switched off is absent, and one that is failing appears here under its own name with
its `state` and `note`.

### The `embeddings` row

| Field | What it is |
|---|---|
| `state` | `unknown` until the model has answered once · `ok` while its last word was an answer · `degraded` after one or two refusals in a row · `down` after three |
| `note` | what happened: how many refusals in a row since it last answered, and the last of them |
| `lanes` | the three lanes — `query` (your searches), `live` (a folder being read now) and `bulk` (the rest) — each with its `depth`, how many texts it holds |
| `last_answer_ago_s` | how long ago the model last answered; `null` if it never has |
| `last_refusal` | the last refusal: `detail` and `ago_s`; `null` when there was none |

Settings that name no model get `off`. Decide by `note`, not by `state` alone: `down` covers both a
server that answers with errors and one that stopped answering.

### The `extractor` row

The extractor is a separate program that reads what the engine does not: spreadsheets, presentations,
LibreOffice and Apple documents, PDFs with pictures or empty pages; scans only with its optional reader
for them. It is connected with `reading.url`; without that setting the row says `off` and nothing here
concerns you.

| `state` | When |
|---|---|
| `off` | `reading.url` is not set. `note` then says how many documents wait for one and what to do: name the extractor, or shut those kinds out by a rule of their folder |
| `unknown` | it has not answered yet, or its answer could not be read |
| `ok` | it answers, and every format it names has a working reader. A `note` may still name a reader it does without |
| `degraded` | it answers and cannot do all of its work: a format has no working reader, or something around it is wrong. `note` says which |
| `down` | it does not answer; `note` carries the error |

| Field | What it is |
|---|---|
| `readers` | what it reads now: `name`, `extensions`, `version` of each reader |
| `unavailable_readers` | readers that do not work: `name`, `reason`, `extensions`. An empty `extensions` means no format is lost by it |
| `waiting` | files not read yet, counted by reason — `to_be_sent` is its turn, `put_off` a pause after a failure. `null` when the count could not be made, and `waiting_note` then says why |
| `sent` | files the extractor has and has not answered for |
| `fails_on` | how many documents it refused and the engine will not send again |
| `last_answer_ago_s` | how long ago it last answered |

A file refused for good — damaged, too big, no text on any page — is not sent again until the file or its
reader changes. `sent` standing above zero with a growing `last_answer_ago_s` means the extractor took a
file and is silent about it: look at the extractor. `get_embedding_errors` names the files one by one.

### The `file_events` row

The operating system tells the engine about every edit. Once a minute the engine writes a small file of its
own and checks that the event arrives. When it does not, the engine opens a new subscription and walks the
folders for what was missed. Wait, and do not restart or reindex: a missed edit is usually found within a
few minutes. While the event service of the system does not answer, the folders are walked less and less
often, down to once an hour, and edits are found with that delay.

| `state` | When |
|---|---|
| `ok` | events arrive, and no folder is owed a walk |
| `degraded` | events do not arrive, for every folder or for some, or they arrive again and some folders are still to be walked. `note` says which and why |
| `unknown` | not checked yet, no folder is watched, the check cannot be made, or its file was written and the event did not come; `note` says why |

| Field | What it is |
|---|---|
| `since` | since when the events have not arrived; `null` in every other case |
| `checked_at` | when the last check was made |

The check covers this machine only. An edit made from another computer on a network drive may bring no
event while the row says `ok`.

## The `loop` block

How often the engine's event loop stood still since the process started: the loop answers every request, so
a stand-still shows as a pause in every answer at once.

| Field | What it is |
|---|---|
| `enabled` | `false` when the watch is off (`server.loop_stall_seconds: 0`); the other fields are then `null` — nothing was measured, not that nothing happened |
| `stalls_total` | how many stand-stills the watch has seen |
| `worst_late_s` · `last_late_s` | how late the loop was in the worst and in the last stand-still, in seconds |
| `last_at` | when the last one happened, a Unix time, `null` if none |
| `threads_held_total` | how many times a thread was held by one piece of work longer than the limit allows |

The stack the loop stood in is in the engine's own journal, `logs/letapis.log` in its home (the **Logs**
button on the engine row). The counters start from zero when the engine starts.

## The `moved` block

What the engine took over from the one that was here before, and what it could not.

| Field | What it is |
|---|---|
| `folders` | how many watched folders came over |
| `forgotten_documents` | how many forgotten documents came over with them |
| `not_moved` | how many things did not come over; each is named in the report, one line a thing |
| `report` | where that report lies: `data/moved.json` in the engine's home |
| `vectors` | what was taken from the old database instead of calling the model: `source` (`closed` when the walk over it is over), `chunks_taken` and `chunks_counted`, `files_proven` and `files_refused` with `folders_with_refused`, `files_not_found`, and `report` — the folders named there |

The move happens once, at the first start after you install; later starts add nothing to it and change
nothing the new engine has done.
