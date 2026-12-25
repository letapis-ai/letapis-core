# The two models

The models the engine is built against, their addresses, checksums and vector width, and how the
panel runs them.


letapis needs two small models:

* the **embedder** turns text into a vector. Every file the engine indexes goes through it
  once, and so does every query you type.
* the **reranker** re-orders the candidates the search returned by reading each one against
  the query.

Both run under `llama-server`, which comes with llama.cpp (`brew install llama.cpp`) and uses the
GPU through Metal.


## Specification

| | Embedder | Reranker |
|---|---|---|
| Model | Harrier-OSS v1 0.6B | Qwen3-Reranker 0.6B |
| Format | GGUF, `Q8_0` | GGUF, `Q8_0` |
| File the card expects | `~/models/harrier-oss-v1-0.6b-Q8_0.gguf` | `~/models/Qwen3-Reranker-0.6B.Q8_0.gguf` |
| Weights on disk | ~610 MiB | ~610 MiB |
| Resident memory, idle | weights plus the KV cache for `ctx` | **1.3–1.5 GB** |
| Listens on | `127.0.0.1:12436` | `127.0.0.1:8086` |
| Health endpoint | `/v1/models` | `/health` |
| Output dimensions | **1024** | — (returns scores) |
| Context window | 8192, of the model's own 32768 | 8192 |
| Batch it processes at once | 512 (embedding mode clamps to it) | the context size |
| Alias it serves under | `harrier-0.6b` | `qwen3-reranker-0.6b` |
| Log | `/tmp/letapis-embedder.log` | `/tmp/letapis-reranker.log` |

If a service card and this table disagree on a context window, port, alias or file path, the card is
what runs.

The reranker's memory is measured at idle with a context of 4096; serving traffic adds to it.

**Why the reranker's batch follows its context.** A batch smaller than the context makes the
server refuse any document that does not fit it — `input is too large to process` — and cancel
the whole batch, throwing away the neighbours it had already scored. The engine loses that call
and stops ranking for half a minute; results keep coming in raw fusion order, without a warning.
The engine trims documents by **characters** (`reranker.max_doc_chars`) and the server counts
**tokens**, so Cyrillic or dense text exceeds a small batch first. The script sets the batch to `ctx`;
if you change `ctx` on the card, the batch follows.

**The embedder's memory** is mostly key-value cache: the server reserves the whole context window, so
the card's `ctx` decides the size of the process. To use less memory, lower it
([services.md](services.md)).


## The dimension contract

The engine's configuration sets the vector size (`embeddings.dimensions`), and the Qdrant collection
is created with it. The embedder must produce vectors of that size: **1024** with the model above.

Change the embedder for one with a different output size and the existing collection stops
accepting writes; a collection built at the new size cannot be searched with vectors from the
old one. Changing embedder means re-indexing from scratch.


## Where the weights come from

| | Embedder | Reranker |
|---|---|---|
| Repository | [majentik/harrier-oss-v1-0.6b-GGUF-Q8_0](https://huggingface.co/majentik/harrier-oss-v1-0.6b-GGUF-Q8_0) | [ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF](https://huggingface.co/ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF) |
| File there | `harrier-0.6b-Q8_0.gguf` | `qwen3-reranker-0.6b-q8_0.gguf` |
| Licence | MIT | Apache-2.0 |
| Upstream model | `microsoft/harrier-oss-v1-0.6b` | `Qwen/Qwen3-Reranker-0.6B` |

Both files are named differently on the hub than the cards expect. [The install guide](../ONBOARDING.md#5-the-two-models)
downloads them straight into the right names.

**Checksums.** Verify what you downloaded:

```bash
shasum -a 256 ~/models/harrier-oss-v1-0.6b-Q8_0.gguf ~/models/Qwen3-Reranker-0.6B.Q8_0.gguf
```

* the embedder: `072a0be84fae7673bc1391d493580336b84d798a1a0bb504a5c5da3d7d00c4b9`;
* the reranker: `22c9979ce4fbcdc5acdc310c6641c32797eff1aa980b8f7a2db8a8ea23429a48`. The memory
  figures on this page were measured on another conversion of the same model and quantisation.


## Required flags

Each launch script passes flags that set the server's mode. They are not card settings.

* the embedder runs with `--embedding`. Without it the server still answers `/v1/models`, and
  `/v1/embeddings` simply does not exist, so the health lamp goes green on a server that
  cannot do the one thing it is there for.
* the reranker runs with `--reranking --pooling rank`. Drop either and you get the same trap:
  a green lamp on a server that is no longer a reranker.

If you replace a model or edit `~/.config/letapis-app/services/embedder.sh` or `reranker.sh`, keep
these flags.


## Replacing a model

To use another file, for example a smaller `Q4_K_M` quantisation, put it in `~/models/` and change
the `model:` line in the service's card. The pencil button on the row opens the card.

Two things to check before you do:

1. **Dimensions**, for the embedder: see the dimension contract above.
2. **The kind of model.** A reranker put in the embedder's place, or the reverse, gives poor results
   while every row stays green.


## If a model will not start

The launch scripts write one of three lines to the log:

| In the log | Means |
|---|---|
| `FATAL: 'llama-server' not found in PATH` | llama.cpp is not installed, or is somewhere `PATH` does not reach. Install it, or add a `bin:` line to the card with the full path |
| `FATAL: model weights not found: <path>` | the file is not there, or is named differently |
| `FATAL: unknown engine '<value>'` | the card's `engine:` value is misspelt — it must be `llama-cpp` |

Open the log from the panel with the **Logs** button on the row.
