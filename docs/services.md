# Services and their cards

The panel reads one index file and one card per service. You can change a port, move a model or add a
service by editing them.

## The layout

```
~/.config/letapis-app/
├── services.yaml            the index: start order + the autostart switch
└── services/
    ├── qdrant.yaml          one card per service
    ├── embedder.yaml
    ├── embedder.sh          the script a card's start line invokes
    └── …
```

The index lists the cards in **start order**, top down: the database, the models, then the engine.

```yaml
autostart:
  boot_stack: true
services:
  - conf: ~/.config/letapis-app/services/qdrant.yaml
  - conf: ~/.config/letapis-app/services/embedder.yaml
  - conf: ~/.config/letapis-app/services/reranker.yaml
  - conf: ~/.config/letapis-app/services/letapis-bin.yaml
```

The panel's **Autostart** switch sets both `boot_stack` and the login item.

## A card, field by field

```yaml
id: reranker                                   # unique, internal
name: Reranker                                 # what the row is called
health:
  kind: http                                   # http | command | letapis
  url: http://127.0.0.1:8086/health
start: nohup bash ~/.config/letapis-app/services/reranker.sh &
restart_policy: manual                         # manual | auto | unmanaged
stop:
  kind: port                                   # port | container
  port: 8086
logs:
  kind: file                                   # file | container
  path: /tmp/letapis-reranker.log
config:
  file: ~/.config/letapis-app/services/reranker.yaml
  params:
    engine: llama-cpp
    model: ~/models/Qwen3-Reranker-0.6B.Q8_0.gguf
    alias: qwen3-reranker-0.6b
    port: '8086'
    host: 127.0.0.1
    ctx: '8192'
```

| Field | What it decides |
|---|---|
| `health` | how the lamp is lit. `http` — a GET returning 2xx. `command` — a shell command exiting 0. `letapis` — the same 2xx rule, but the reply is also read as an engine health payload, which is where the version and update lines on the engine row come from |
| `start` | the command the Start button runs. Absent → no Start button |
| `stop` | `port` kills whatever process tree is listening there; `container` stops a container. Absent → no Stop button |
| `logs` | what the Logs button opens: a file in Console, or the container's log in a terminal |
| `requires_runtime` | the card is shown only when that container runtime is on the machine. `docker`, `podman`, or `any` for a card that works with whichever one is present. Absent → the card is always shown |
| `config.file` | what the pencil button opens |
| `config.params` | key/value pairs handed to the start command as environment, upper-cased and prefixed: `port: '8086'` arrives as `LETAPIS_SVC_PORT=8086` |

## Cards that run a container

None of the cards the stack needs runs a container: Qdrant, the models and the engine are ordinary
programs. A service of your own may run in one, and the panel can supervise it too.

Write `{{runtime}}` in place of the runtime name. The panel substitutes the runtime it found; with both
docker and podman, the one it prefers:

```yaml
id: minio                                      # a service of your own, not part of letapis
name: MinIO
requires_runtime: any                          # docker | podman | any
health:
  kind: http
  url: http://127.0.0.1:9000/minio/health/live
start: '{{runtime}} start my-minio'
stop:
  kind: container
  container: my-minio
  runtime: '{{runtime}}'                       # the marker belongs here too
logs:
  kind: container
  container: my-minio
  runtime: '{{runtime}}'
```

**Put the marker everywhere the runtime is named**, `stop` and `logs` included. Otherwise the card
starts under either runtime and cannot be stopped under one of them.

Use `kind: container` for a container card. `kind: docker` is also accepted but takes no `runtime`
field, so on a machine with only Podman its Stop fails.

Podman on macOS needs its virtual machine running before containers start (`podman machine start`).

A card whose runtime is not installed is hidden and does not turn the menu-bar icon red.

**The panel passes `params` to the script unchanged.** The script decides which flag each one becomes,
so you change a model runtime by editing the `.sh` file.

The engine's and Qdrant's cards have two more fields, which identify their own process:

| Field | What it decides |
|---|---|
| `owner_hint` | a label only — a fallback process name, used when a card declares no `owner_exe_roots` |
| `owner_exe_roots` | the directories a process must be running from to count as *this card's* process |

A row is an engine when its card has `health: kind: letapis`. It shows the version on disk when its
`start:` line launches the engine executable.

With `owner_exe_roots`, a copy of the program launched from another directory is not treated as this
card's process, even with the same name. [panel.md](panel.md) shows what the panel says about a port
held by another process.

The embedder's and reranker's cards have no `owner_exe_roots`, because `llama-server` comes from your
`PATH`. Their rows are green whenever something answers on 12436 or 8086.

If you set `llama-server` with a `bin:` parameter (below), you can add `owner_exe_roots` to match. Give
the two model cards different directories: the panel warns when two cards claim the same one.

A card that runs a container cannot be checked: the runtime's process holds the port.

On a checked row (engine, Qdrant) green means the card's own process answers. On other rows it means
something answers at that address; if a service refuses to start while its row is green, read its log.

## Common changes

**Move a model, or use different weights.** Edit `model:` in the card. The pencil button on the
row opens the right file.

```yaml
config:
  params:
    model: /Volumes/big-disk/models/my-reranker.gguf
```

**Change a port.** It appears in three places in one card — `health.url`, `stop.port` and
`config.params.port` — and all three must agree. The first is how the panel checks the service,
the second is how it stops it, the third is what the service binds.

**Point at a runtime outside `PATH`.** Add a `bin:` parameter with the full path to
`llama-server`.

**Change how the weights are loaded.** The shipped script passes no `--load-mode` flag, so
`llama-server` uses its default `auto`: the weights are memory-mapped when the platform
supports it, and RAM then tracks what the server actually touches (~0.5 GiB against ~1.4 GiB
for the 0.6B Q8 reranker). To change it, edit the `exec` line: `--load-mode none` reads the file in without mapping — what `--no-mmap` did before
llama.cpp 1.1.0 removed that flag — and `--load-mode mlock` forces the model to stay in RAM
instead of swapping. Change it only if the machine runs short of free RAM. A script without a load flag starts on any
llama.cpp version. The panel does not overwrite an existing `reranker.sh`, so if the Reranker stopped starting after you updated
`llama.cpp` to 1.1.0, remove `--no-mmap` from `~/.config/letapis-app/services/reranker.sh`
and restart the row.

**Add a service of your own.** Write a card, put it in `services/`, and add a `conf:` line to
`services.yaml` where you want it in the start order.

**Remove one.** Delete its `conf:` line from `services.yaml` — and leave its name in `seeded:`
below. The card file can stay; nothing loads it once the pointer is gone.

`seeded:` records which cards the panel wrote. If you delete the name there too, the panel writes the
card again at the next launch.

## After editing

Press **↻** in the panel. It re-reads the configuration and health. Running services are not restarted.

If a file has a syntax error the panel says so rather than starting with half a stack.

## Ports, all together

| Service | Port | Bound to |
|---|---|---|
| Qdrant | 6333 REST, 6334 gRPC | whatever its own config binds — `~/.local/letapis-qdrant/config.yaml` |
| Embedder | 12436 | `127.0.0.1` — the card's `host` |
| Reranker | 8086 | `127.0.0.1` — the card's `host` |
| letapis-core | 3131 | whatever its own configuration says |

Both model servers listen on `127.0.0.1`, the `host` value in the card's `config.params`
(`LETAPIS_SVC_HOST`, the server's `--host`). Change it only if another machine must call them: any other
address exposes the server to the network. The engine's address is `server.host` in
`~/.config/letapis/config.yaml` —
[ONBOARDING.md § 3](../ONBOARDING.md#3-what-the-first-launch-made-for-you) describes it.
