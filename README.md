# Klauso

**Klauso** is a Python terminal harness built directly on the **Anthropic Messages API**, with no agent framework: an asyncio lead agent with streaming, parallel tool execution, YAML permissions, an event bus, persisted sessions, context compaction, todos and a task graph, skills, background shell jobs, optional teammate threads and autonomous workers, git worktrees, MCP tools over stdio, HTTP or SSE, parallel subagents with a cap and Ctrl+C cancel, an ambient mode that takes tasks over a signed HTTP endpoint, outbound webhooks, and cooperative interrupts.

Install from [PyPI](https://pypi.org/project/klauso/) or from a checkout. Maintainer publishing steps: [docs/PUBLISHING.md](docs/PUBLISHING.md). Manual QA in another folder: [docs/MANUAL_TESTING.md](docs/MANUAL_TESTING.md).

## Quick start (pip / pipx)

| Step | Command / action |
|------|------------------|
| 1 | `pipx install klauso` **or** `pip install klauso` |
| 2 | `cd` your project (workspace) |
| 3 | Copy [`.env.example`](.env.example) to `.env` in that directory and set `ANTHROPIC_API_KEY` |
| 4 | Run `klauso` |

Optional CLI flags (set before other imports; use for non-default layout):

| Flag | Effect |
|------|--------|
| `--workspace DIR` | Sets `KLAUSO_WORKSPACE` (default: current directory). |
| `--config-dir DIR` | Sets `KLAUSO_CONFIG_DIR` for `permissions.yaml` and `mcp_config.yaml`. |
| `--skills-dir DIR` | Sets `KLAUSO_SKILLS_DIR` for `list_skills` / `load_skill`. |

If `./config/permissions.yaml` (and `mcp_config.yaml`) are missing, Klauso **seeds** them from bundled defaults on first run. If `./skills/` is empty or missing, bundled skills under the package are used.

## Quick start (from this repository)

| Step | Command / action |
|------|------------------|
| 1 | `cd` to repository root |
| 2 | `python3 -m venv .venv && source .venv/bin/activate` |
| 3 | `pip install -e ".[dev]"` |
| 4 | `cp .env.example .env` and set `ANTHROPIC_API_KEY` |
| 5 | `klauso` **or** `python -m klauso` |

Environment variables are loaded from **`<workspace>/.env`** first, then process environment (see `klauso.core.client`).

## Architecture at a glance

| Layer | Role |
|-------|------|
| **`klauso/cli.py`** | Async REPL, session commands, MCP async context, workers/teammates, drives `run_until_idle`. |
| **`klauso/core/`** | `client` (Anthropic + `dotenv`), `settings` (model, cache mode, feature flags, `CONFIG_DIR`, `SKILLS_DIR`). |
| **`klauso/harness/`** | Agent loop, tool merge + dispatch, MCP lifespan, events, interrupts, sessions, cache, tasks/todos, background bash, teams, worktrees, sync dispatch, webhooks, ambient task endpoint. |
| **`klauso/tools/`** | JSON tool schemas, permission checks, filesystem/shell builtins. |
| **`klauso/memory/`** | History compression + `.agent_memory.md`. |
| **`klauso/subagents/`** | `spawn_subagent`, run in parallel up to a cap, with timeout, turn cap and Ctrl+C cancel. |
| **`klauso/utils/`** | Message serialization for saved sessions. |
| **`config/`** (in workspace) | `permissions.yaml`, `mcp_config.yaml` — see [docs/CONFIGURATION.md](docs/CONFIGURATION.md). Defaults ship in `klauso/resources/`. |
| **`skills/`** (optional) | `SKILL.md` per folder; else bundled skills. |

### Turn lifecycle

```mermaid
sequenceDiagram
  participant U as Operator
  participant O as Turn orchestrator
  participant M as Model service
  participant T as Tool gateway

  U->>O: Conversation state + new input
  O->>O: Apply queued interrupts
  O->>M: Request streamed completion (tools + policy context)
  M-->>O: Assistant output (text and/or tool requests)
  alt No tools requested
    O-->>U: End turn
  else Tools requested
    O->>O: Run tool batch concurrently
    par Each tool in batch
      T->>T: Before-tool observers
      T->>T: Permission / policy check
      T->>T: Invoke local or remote handler
      T->>T: After-tool observers or error reporting
    end
    O->>O: Attach tool outcomes to conversation
    O->>M: Request next completion
  end
```

## Repository layout (development)

| Path | Contents |
|------|----------|
| `src/klauso/` | Installable package (`cli`, `core`, `harness`, `tools`, …) |
| `src/klauso/resources/` | Default `permissions.yaml`, `mcp_config.yaml`, bundled `skills/` |
| `pyproject.toml` | PEP 621 metadata, `klauso` console script, dependencies |
| `tests/` | Pytest |

## Tools exposed to the lead agent

Built-ins, todos, tasks, skills, background bash, teams (optional), worktrees, subagent, and dynamic `mcp__<server>__<name>` from `mcp_config.yaml`.

Default MCP servers in packaged defaults: **filesystem** (`@modelcontextprotocol/server-filesystem`) and **GitHub** (`@modelcontextprotocol/server-github`). Add more entries under `servers:` in `config/mcp_config.yaml`: `transport: stdio` with a command, or `transport: http` / `sse` with a `url` and optional `headers` for remote servers. GitHub tools expect a suitable token in the environment (e.g. `GITHUB_TOKEN`).

## Runtime artifacts

| Artifact | Purpose |
|----------|---------|
| `.sessions/*.json` | Persisted `messages` + metadata |
| `.agent_todo.json` | Todo list |
| `.agent_tasks.json` | Task board |
| `.mailboxes/*.jsonl` | Lead ↔ teammate messages |
| `.agent_events.log` | Hook logger output and failed webhook deliveries |
| `.agent_memory.md` | Compaction summaries |

## Configuration

| Variable | Effect |
|----------|--------|
| `ANTHROPIC_API_KEY` | Required for API calls |
| `MODEL_ID` | Default `claude-sonnet-5-6` |
| `ANTHROPIC_BASE_URL` | Optional gateway |
| `CACHE_MODE` | `anthropic` (default) or `off` |
| `ENABLE_TEAMS` | `1` / `0` |
| `ENABLE_AUTONOMOUS_WORKERS` | `1` / `0` |
| `HARNESS_DEBUG` | Extra logging |
| `SUBAGENT_MAX_PARALLEL` | Subagents running at once (default `4`) |
| `SUBAGENT_MAX_TURNS` / `SUBAGENT_TIMEOUT_S` | Per-subagent turn cap (`30`) and time limit (`600`) |
| `WORKER_MAX_TURNS` | Turn cap for each autonomous worker task (`50`) |
| `KLAUSO_WEBHOOK_SECRET` | Shared secret for the ambient endpoint and webhook signatures |
| `KLAUSO_SERVE_HOST` / `KLAUSO_SERVE_PORT` | Ambient endpoint address (default `127.0.0.1:8765`) |
| `KLAUSO_WORKSPACE` | Workspace root (optional; default `.`) |
| `KLAUSO_CONFIG_DIR` | Directory with `permissions.yaml`, `mcp_config.yaml` and `webhooks.yaml` |
| `KLAUSO_SKILLS_DIR` | Skills root directory |

YAML details: [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

## REPL commands

| Command | Behavior |
|---------|----------|
| *(normal text)* | User message; model runs; session saved after turn |
| `:sessions` | List saved sessions |
| `:resume <id>` | Load session |
| `:fork <id>` | Copy session to new id |
| `:title <text>` | Rename session |
| `:save` | Persist now |
| `q` / `exit` / `quit` | Save and exit |
| Ctrl+C during stream | Abort stream; interrupt may be injected |
| Ctrl+C during tools | Cancel running subagents after their current turn; the interrupt reaches the model with the tool results |

## Optional LiteLLM gateway

1. Optionally add `litellm[proxy]` to your environment.
2. Run LiteLLM with your config.
3. Point `.env` at `ANTHROPIC_BASE_URL` and align `MODEL_ID`.

If the proxy rejects prompt caching, set `CACHE_MODE=off`.

## Tests

```bash
python3 -m pip install -e ".[dev]"
python3 -m pytest tests/ -q
```

## Publishing to PyPI

See **[docs/PUBLISHING.md](docs/PUBLISHING.md)** for what credentials or PyPI settings are required. This repo includes **[.github/workflows/publish.yml](.github/workflows/publish.yml)** for **Trusted Publishing** (OIDC) when you publish a **GitHub Release**; configure the pending publisher on PyPI for your repository and workflow name first.

## ADR: Anthropic-native tool protocol

The harness uses the **Anthropic Python SDK** (`tool_use` / `tool_result`). Optional gateways may require `CACHE_MODE=off`.

## Ambient mode

`klauso ambient` runs with no REPL. A local endpoint takes signed task requests, autonomous workers claim them from the task board and run them, and each task event is posted to the webhooks in `config/webhooks.yaml`.

```bash
export KLAUSO_WEBHOOK_SECRET=change-me
klauso ambient --workers 2            # listens on 127.0.0.1:8765
```

Queue a task from anywhere that holds the secret:

```bash
BODY='{"description": "Add a CHANGELOG entry for the last commit", "priority": "high"}'
SIG="sha256=$(printf '%s' "$BODY" | openssl dgst -sha256 -hmac "$KLAUSO_WEBHOOK_SECRET" -hex | sed 's/^.* //')"
curl -s -X POST http://127.0.0.1:8765/tasks -H "X-Klauso-Signature: $SIG" -d "$BODY"
```

| Route | Notes |
|-------|-------|
| `POST /tasks` | Body `{description, priority?, depends_on?}`, signed; returns `201 {id, status}` |
| `GET /tasks` | Task board; sign an empty body |
| `GET /health` | No signature |

Each webhook gets a JSON POST such as `{"event": "task_completed", "at": "...", "data": {"task": {...}}}`, with `X-Klauso-Event` and, when the secret is set, `X-Klauso-Signature: sha256=<HMAC-SHA256 of the body>`. Events: `task_created`, `task_claimed`, `task_completed`, `task_failed`, `background_done`. Delivery runs on its own thread with three tries, so a slow receiver never blocks an agent. [examples/webhook_receiver.py](examples/webhook_receiver.py) prints what arrives.

Background agents (workers, teammates, subagents) follow `permissions.yaml` too. Nobody is there to answer `ask_user` rules, so those calls are denied.

The **exportable package** goal is addressed by this **Klauso** distribution (`pip install klauso`).
