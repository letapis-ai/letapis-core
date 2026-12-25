# letapis-core

![How letapis answers](assets/letapis-map.gif)

Documentation for installing and licensing the letapis engine, and the **MCP proxy** that connects an
assistant to it.

The engine is licensed and is not in this repository. You receive it from us with your licence key;
there is no public download.

**Installing for the first time? → [ONBOARDING.md](ONBOARDING.md).** The whole path on one page,
in order, with a box to tick at every step. The pages below are the long versions of its steps.

## Start here

| If you want to | Go to |
|---|---|
| Put the engine on a Mac that already has the panel | [ONBOARDING.md#6-the-engine](ONBOARDING.md#6-the-engine) |
| Log this machine in, or understand a refusal | [docs/licence.md](docs/licence.md) |
| Point Claude Code, opencode or another client at it | [letapis-mcp/README.md](letapis-mcp/README.md) |
| Know which models it is built against | [docs/models.md](docs/models.md) |
| Run the embedder under vllm-mlx instead of llama.cpp | [docs/vllm/README.md](docs/vllm/README.md) |
| Go back to a previous engine version | [docs/updating.md](docs/updating.md) |
| See what changed in this version | [docs/release-notes.md](docs/release-notes.md) |

The panel, which starts Qdrant, the two model servers and the engine, is
[letapis-ai/letapis-panel](https://github.com/letapis-ai/letapis-panel).

## The MCP proxy

`letapis-mcp` is a thin proxy: it asks the engine what tools it has (`GET /api/v1/tools`) and
passes them through unchanged. It holds no tool definitions of its own, so a new engine tool appears
without updating the proxy.

It is a Python package: install it, point it at your engine with `LETAPIS_SERVER_URL`,
and register it with your client. [letapis-mcp/README.md](letapis-mcp/README.md) has the config
blocks for the common clients.

## Something wrong, something missing?

Open an issue on this repository. It is the one place you can reach us about the engine.

