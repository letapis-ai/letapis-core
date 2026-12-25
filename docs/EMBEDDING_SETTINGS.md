# Embedding settings

The panel writes a working config on first launch. Read this page when you change the embedder or tune
for a bigger machine.

## The window

The window is the longest text the engine sends to the embedder in one piece:

```
window (characters) = token_batch_size × chars_per_token
```

The panel writes `token_batch_size: 2048` and `chars_per_token: 2`, a window of 4096 characters. 2048
is also the engine's default.

Every chunk is sent with a one-line header naming its file, so the chunk and the header must fit in the
window together. The engine reserves up to 192 characters for the header.

With `chunk_size: 1024`:

| `token_batch_size` | Window | Result |
|---|---|---|
| 2048 | 4096 | chunks are cut at the structure of the file |
| 512 | 1024 | markdown and code chunks come out shorter, so there are more of them; PDF and Word chunks are split in two |

Nothing is dropped or refused at either value. Files indexed with a smaller window keep their chunks
until they change or you run `force_reindex` on their folder.

To get coarser or finer search results, change `chunk_size`, not the window. `chunk_size` is the number
of non-blank characters a chunk aims at.

## The embedder's limit

`token_batch_size` must not exceed the longest input your embedding server accepts.

### llama-server (installed by the panel)

The panel's `embedder.sh` starts it with these flags:

| Flag | Why |
|---|---|
| `--batch-size 512 --ubatch-size 512` | in embedding mode the server clamps both to 512. These flags do not limit the length of an input, and `token_batch_size` does not have to match them |
| `--parallel 1` | the default is 4, and four slots embedding at once corrupt memory inside the library |
| `--cache-ram 0` | the prompt cache (8192 MiB by default) is never reused, because chunks share no prefixes |
| `--ctx-size` | the default is 32768 per slot, and the server reserves a KV cache for that size |

Do not remove them. Without them the server can abort under indexing load while the panel's lamp stays
green.

### Other servers

Do not add a batch-limiting flag to vllm-mlx. With one, it splits a longer input into sub-batches and
the process exits with code 133 on the second one, without a log line. Short inputs keep working, so the
embedder fails only on long chunks.

Before you raise `token_batch_size` on another server, send it inputs of growing length and see where it
stops answering.

## One call carries several texts: `call_batch_tokens`

`call_batch_tokens` is the token budget of one embedding request. The engine packs several chunks into
it. The default is 8192. It must be at least `token_batch_size`; otherwise the engine refuses the config
and names both numbers.

Choose it by the server:

| The server | Set | Why |
|---|---|---|
| answers one call at a time (vllm-mlx on Apple silicon) | `call_batch_tokens: 2048`, `sender_workers: 1` | more calls in flight do not make the model faster and make a search query wait behind them. Measured: a search during indexing took 2.57 s with 4 workers and 8192, 1.11 s with 1 worker and 2048; the indexing pass took about a fifth longer |
| charges per call (llama-server, a hosted API) | `call_batch_tokens: 8192` (default) | fewer calls spend less time on per-call overhead. Not measured for search speed |

## Changing settings after indexing

- `dimensions`: the vector width; it must equal what the model produces. Changing it requires a full
  reindex.
- `chunk_size`, `chunk_overlap`, `chars_per_token`: how text is cut. A change applies to files indexed
  from then on; run `force_reindex` on a folder to apply it to files already indexed.
- `timeout_seconds`, `sender_workers`, `call_batch_tokens`: pace only. Change them at any time.

The engine no longer reads `delay_ms` and `idle_timeout_ms`; you can delete them.

## Where the settings live

| Place | What it is |
|---|---|
| `~/.config/letapis/config.yaml` (or the file `LETAPIS_CONFIG_FILE` points at) | the engine's settings. The panel writes it once and does not touch it again |
| `~/.config/letapis-app/services/*.yaml` and `*.sh` | the service cards and launch scripts. They start the programs |
| `config/default/letapis/config.yaml` in this repository | a commented sample |

The cards are the source of addresses. If you change a port in a card, change it in the config too.

## Checking your setup

```sh
# is the embedder up and which model does it serve
curl -s 127.0.0.1:12436/v1/models

# does it answer with a vector
curl -s -X POST 127.0.0.1:12436/v1/embeddings \
  -H 'Content-Type: application/json' \
  -d '{"model":"<the alias from your card>","input":"probe"}' \
  | head -c 200
```

If the model name is refused, use the exact name the server reports in `/v1/models`.
