# The health endpoint

`GET /api/v1/health` answers what the running process knows about itself. The panel polls it every
five seconds, and it is the first thing to read when something looks wrong. The path needs the
prefix: `/health` without `/api/v1` answers `404`. `/api/v1/ping` is the cheap liveness check that
never touches the store.

The answer is built from in-memory facts, not from work done on the call. The one thing measured
live is the store probe behind `status`; every other field reads a value the process already holds,
which is why a five-second wave stays cheap and why each cached figure carries its own age — a
stale number and a fresh one must never look identical.

## The top-level fields

| Field | What it answers |
|---|---|
| `status` | `ok` or `degraded` — and it is about the STORE only: the result of the single store probe this call makes |
| `service` | `letapis-core` — tells the panel the payload is an engine's answer and not the generic `2xx` of some other service |
| `version` | the version this process started as — never re-read from disk, so a binary swapped under a running engine does not change what the engine says about itself |
| `update` | the in-memory snapshot of whether a newer release exists: `latest`, `available`, `checked_at`, `channel` (`never` / `ok` / `error`) and `note`. A snapshot, never a fetch on this call; [updating.md](updating.md) explains each state |
| `dependencies` | what the engine leans on and how each is doing — the rows below |
| `gap` | the embedding gap of the corpus: how many files have no vector, and why — the block below |

`status` being `degraded` does not empty the answer. `service`, `version`, `update` and `gap` are
process facts and stay present while the store is down, so a live engine is never reported as
unidentified.

## The `dependencies` rows

| Row | What it says |
|---|---|
| `storage` | the store this engine leans on: `state`, plus `qdrant_version`, `qdrant_commit`, `transport` (`grpc` / `rest`) and `port`. `unknown` instead of a version means the store did not answer near start, and the engine does not guess |
| `reranker` | `state` from the last outcome the engine saw, not from a config switch: `off` when configured out, `unknown` until a call has been made (the `note` then counts documents left unscored if the engine declined to send), `ok` while the last call answered — naming unscored documents if some remained — and `degraded` with the last error after a failure |
| `embeddings` | the embedder's own ledger, the row below |

### The `embeddings` row

The row used to answer `unknown, but the service reports no liveness signal` forever: an enabled
embedder had nothing to point at. It now reads from the calls that actually reached the model, and
carries their numbers:

| Field | What it is |
|---|---|
| `state` | `unknown` until the model has answered or refused once · `ok` while its last word was an answer · `degraded` after one or two refusals in a row · `down` after three |
| `note` | the last refusal's message, when there was one |
| `backlog_chunks` | how many chunks are owed a vector right now |
| `lanes` | the three lanes (`query`, `live`, `bulk`), each with its `depth` (calls waiting) and its `limit` (the queue ceiling) |
| `refused` | refusals counted per reason |
| `last_refusal` | the refusal itself, named |
| `last_answer_ago_s` · `avg_call_s` | how long ago the model last answered, and how long its calls took on average |

Read it as a ledger, not a lamp: the state words come from what the model answered, and the numbers
beside them come from the same record. A disabled embedder still answers `off`, and one never wired
into the process `unknown`.

## The `gap` block

How many files have no vector, and why each of them has none. It is a snapshot for the same reason
`update` is: computing the breakdown costs `1 + N` store counts, where `N` is the size of the gap,
and a background loop fills it every fifteen minutes. The cost follows the gap, not the corpus.

| Field | What it is |
|---|---|
| `channel` | `never` (not measured yet, no numbers at all) · `ok` (measured) · `error` (could not measure; the last good numbers and their stamp stay put — a failure is not a measurement, so no fresh time is stamped) |
| `measured_at` · `age_seconds` | when the numbers were taken, and how old they are. The age is computed by the answering side, so a clock skew between machines cannot fake it |
| `total` | how many files have no vector |
| `reasons` | the count per reason, the classes below. Every class is present even at zero: an absent row reads as "no such class", while a zero is a measurement |
| `complete` · `note` | `false` plus a note like `classified 120 of 340` when the breakdown covers part of the gap rather than the whole of it; a slice presented as the whole is a defect, and this is where it is named |

### The reason classes

Each file with no vector falls into exactly one class, chosen in this order — a recorded error
outranks an inferred state, and what the store holds outranks what a record claims about itself:

| Reason | The file |
|---|---|
| `failed` | a recorded embedding error: a call was attempted and the model refused it |
| `parse_failed` | a recorded parse error: the file could not be read into text |
| `never_attempted` | chunk rows exist in the store; nothing has asked to embed them |
| `not_parsed` | the content is binary — no text to embed was ever expected |
| `chunks_lost` | the record claims chunks, but the store holds none: the document was lost after the claim |
| `no_chunks` | nothing produced chunks and nothing failed |

The numbers move while you watch: the block refreshes every fifteen minutes, and once more as soon
as the `embeddings` row above changes state — the model going down or coming back is exactly when
the old numbers stop being true.
