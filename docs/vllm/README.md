# The other embedder: vllm-mlx

The kit ships **llama.cpp** for both models, and that is the supported path; nothing on this
page is needed to run letapis. **vllm-mlx** is a vLLM-shaped server for Apple silicon and an
alternative for the embedder only; the reranker stays on `llama-server` either way.

It answers on **the same port as the default embedder, `12436`**, and speaks the same
OpenAI-shaped `/v1/embeddings`. The address is a constant here and the runtime is a choice;
that is why the port is shared.

**Use 0.4.1 or newer.** Earlier versions cut every input at 512 tokens without saying so.

**One engine setting must change, or no embeddings are made.** One more is worth changing. The port, the
health route and the card's stop strategy stay.

| | Shipped llama.cpp profile | This page (vllm-mlx) |
|---|---|---|
| Runtime | `llama-server` (llama.cpp) | `vllm-mlx` |
| Weights | `~/models/harrier-oss-v1-0.6b-Q8_0.gguf` (GGUF) | `~/models/harrier-oss-v1-0.6b` (MLX directory) |
| Port | 12436 | 12436 |
| Health | `/v1/models` | `/v1/models` |
| Dimensions | 1024 | 1024 |
| **`embeddings.model`** | `harrier-0.6b` (the alias) | **the absolute model path** |

Also set `embeddings.call_batch_tokens: 2048` (default 8192). vllm-mlx answers one call at a time, and
smaller calls let a search query through sooner during indexing. Keep `sender_workers: 1`
([embedding settings](../EMBEDDING_SETTINGS.md#one-call-carries-several-texts-call_batch_tokens)).

With the same model and width, vectors from both runtimes are comparable, so no reindex is needed.

## The name in `embeddings.model` is not the alias

`--served-model-name` registers a name for `/v1/models` only. The embeddings path refuses it:

```
POST /v1/embeddings  {"model": "harrier-0.6b"}   -> 400
{"detail": "Embedding model 'harrier-0.6b' is not available. This server was started with
--embedding-model /absolute/path/to/harrier-oss-v1-0.6b. Only
'/absolute/path/to/harrier-oss-v1-0.6b' can be used for embeddings."}

POST /v1/embeddings  {"model": "/absolute/path/to/harrier-oss-v1-0.6b"}  -> 200, 1024 floats
```

Set `embeddings.model` to **the path the server was started with**, the one the 400 message names.

**Write it as an absolute path.** The engine does not expand `~` in config values, and the server refuses
`~/models/…`. In the panel's service card `~` is allowed, because `embedder.sh` expands it.

**A green lamp does not mean embeddings work.** The panel checks `/v1/models`, which answers 200 with the
wrong model name too; then every embedding call fails and files get no vectors.

**So check the runtime with a real embedding, never with `/v1/models`:**

```bash
curl -sS http://127.0.0.1:12436/v1/embeddings \
  -H 'Content-Type: application/json' \
  -d "{\"model\": \"$HOME/models/harrier-oss-v1-0.6b\", \"input\": \"probe\"}" \
  | jq '.data[0].embedding | length'
```

`1024` means the embedder works. An HTTP 400 with the text above means the model name is the
alias: fix `embeddings.model`, not the server.

## What changes in your configuration

Change these values on the panel's service card:

```yaml
config:
  params:
    engine: vllm
    model: ~/models/harrier-oss-v1-0.6b     # an MLX directory, not a .gguf file
    served_model_name: harrier-0.6b         # llama.cpp spells this one `alias`
    host: 127.0.0.1
    port: '12436'
logs:
  kind: file
  path: /tmp/vllm-mlx.log                   # llama.cpp writes /tmp/letapis-embedder.log
```

`health`, `port` and `stop` are shared and stay as they are.

The engine's `embeddings` section:

```yaml
embeddings:
  provider: "openai"
  api_url: "http://127.0.0.1:12436"
  model: "/absolute/path/to/harrier-oss-v1-0.6b"   # no `~` here — see above
  dimensions: 1024
  token_batch_size: 2048
  call_batch_tokens: 2048
  chars_per_token: 2
  chunk_size: 1024
  chunk_overlap: 128
  sender_workers: 1
```

`sender_workers` belongs **inside** `embeddings`, not beside it.

## Where it comes from

Install from PyPI with `uv`, a wheel rather than a git checkout:

```bash
uv venv ~/.venv-vllm-mlx --python 3.12
uv pip install --python ~/.venv-vllm-mlx 'vllm-mlx>=0.4.1'
```

The source is [`github.com/waybarrios/vllm-mlx`](https://github.com/waybarrios/vllm-mlx). The address in
the package metadata (`github.com/vllm-mlx/vllm-mlx`) does not exist.

## Running it

```bash
~/.venv-vllm-mlx/bin/vllm-mlx serve ~/models/harrier-oss-v1-0.6b \
  --embedding-model ~/models/harrier-oss-v1-0.6b \
  --served-model-name harrier-0.6b \
  --port 12436 --host 127.0.0.1 \
  --continuous-batching --lazy-load-model
```

Whatever path you pass to `--embedding-model` is the string the engine must put in
`embeddings.model`; see above.

The panel's health probe, stop strategy and port already say `12436` and need no editing. What
you do change is the card's `start:` line. It invokes
`~/.config/letapis-app/services/embedder.sh`, and that script knows `llama-cpp` only. The panel
passes `config.params` through as `LETAPIS_SVC_*` environment and never interprets them
(see [services.md](../services.md)).

Add a branch to the script; do not replace the file.

**First move one line.** The script sets `: "${LETAPIS_SVC_BIN:=llama-server}"` above the `case`, so a new
branch would get `llama-server`. Move that line into the `llama-cpp)` case, then add this case beside it.

```bash
  vllm)
    : "${LETAPIS_SVC_BIN:=$HOME/.venv-vllm-mlx/bin/vllm-mlx}"
    : "${LETAPIS_SVC_SERVED_MODEL_NAME:=harrier-0.6b}"
    LETAPIS_SVC_MODEL="${LETAPIS_SVC_MODEL/#\~/$HOME}"
    if [ ! -x "$LETAPIS_SVC_BIN" ]; then
      echo "FATAL: '$LETAPIS_SVC_BIN' not executable — create the venv or set bin: in this service's yaml"
      exit 1
    fi
    if [ ! -d "$LETAPIS_SVC_MODEL" ]; then
      echo "FATAL: MLX model directory not found: $LETAPIS_SVC_MODEL"
      exit 1
    fi
    exec "$LETAPIS_SVC_BIN" serve "$LETAPIS_SVC_MODEL" \
      --embedding-model "$LETAPIS_SVC_MODEL" \
      --served-model-name "$LETAPIS_SVC_SERVED_MODEL_NAME" \
      --port "$LETAPIS_SVC_PORT" --host "$LETAPIS_SVC_HOST" \
      --continuous-batching --lazy-load-model
    ;;
```

The `*)` case below already refuses an unknown engine by name; extend its message so `vllm` is
listed as expected.
