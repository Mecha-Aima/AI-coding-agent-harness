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
| `--config-dir DIR` | Sets `KLAUSO_CONFIG_DIR` for `permissions.yaml`, `mcp_config.yaml`, and `webhooks.yaml`. |
| `--skills-dir DIR` | Sets `KLAUSO_SKILLS_DIR` for `list_skills` / `load_skill`. |

Klauso seeds missing YAML files under `<workspace>/config/` from bundled defaults. Run `klauso` from the workspace directory so relative tool paths resolve there. `--workspace` selects the workspace for configuration lookup. `--config-dir` selects a different configuration directory. If `./skills/` is empty or missing, Klauso uses its bundled skills.

## Quick start (from this repository)

| Step | Command / action |
|------|------------------|
| 1 | `cd` to repository root |
| 2 | `python3 -m venv .venv && source .venv/bin/activate` |
| 3 | `pip install -e ".[dev]"` |
| 4 | `cp .env.example .env` and set `ANTHROPIC_API_KEY` |
| 5 | `klauso` **or** `python -m klauso` |

The client loads credentials and the gateway URL from `<workspace>/.env` when present. Export `MODEL_ID` and `CACHE_MODE` in the shell before launch to override the defaults. Klauso reads these settings early in startup.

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
| **`config/`** (in workspace) | `permissions.yaml`, `mcp_config.yaml`, `webhooks.yaml`. Defaults ship in `klauso/resources/`. |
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
| `src/klauso/resources/` | Default `permissions.yaml`, `mcp_config.yaml`, `webhooks.yaml`, and bundled `skills/` |
| `pyproject.toml` | PEP 621 metadata, `klauso` console script, dependencies |
| `tests/` | Pytest |

## Tools exposed to the lead agent

Built-ins, todos, tasks, skills, background bash, teams (optional), worktrees, subagent, and dynamic `mcp__<server>__<name>` from `mcp_config.yaml`.

### Remote MCP

Klauso includes stdio configurations for the filesystem and GitHub servers. GitHub tools require a suitable `GITHUB_TOKEN` in the environment. Add remote servers under `servers` in `config/mcp_config.yaml`. This DeepWiki example uses Streamable HTTP and needs no token. [DeepWiki MCP server](https://github.com/mcp/cognitionai/deepwiki)

```yaml
servers:
  - name: deepwiki
    transport: http
    url: https://mcp.deepwiki.com/mcp
```

Use `transport: sse` for an SSE endpoint. For servers that require bearer authentication, add `headers` with `Authorization: "Bearer ${MY_MCP_TOKEN}"` to the server entry, then export `MY_MCP_TOKEN` before launch.

Restart the interactive CLI and look for `[MCP] deepwiki: Connected`. Ask Klauso to call `mcp__deepwiki__read_wiki_structure` with `repoName` set to `pallets/flask`. Configured MCP tools are available to the interactive lead agent only.

### Parallel subagents

Ask the lead agent to issue multiple `spawn_subagent` calls in one turn for independent tasks. For example, ask one subagent to summarize `README.md` and another to summarize `docs/CONFIGURATION.md`, then combine their results. The harness caps concurrent subagents with `SUBAGENT_MAX_PARALLEL` and limits each with `SUBAGENT_MAX_TURNS` and `SUBAGENT_TIMEOUT_S`.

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
| `ANTHROPIC_API_KEY` | Anthropic API key for direct use, or the gateway key when using a proxy |
| `MODEL_ID` | Default `claude-sonnet-5-6` |
| `ANTHROPIC_BASE_URL` | Optional gateway |
| `CACHE_MODE` | `anthropic` (default) or `off` |
| `ENABLE_TEAMS` | `1` / `0` |
| `ENABLE_AUTONOMOUS_WORKERS` | `1` / `0` |
| `HARNESS_DEBUG` | Extra logging |
| `SUBAGENT_MAX_PARALLEL` | Subagents running at once (default `4`) |
| `SUBAGENT_MAX_TURNS` / `SUBAGENT_TIMEOUT_S` | Per-subagent turn cap (`30`) and time limit (`600`) |
| `WORKER_MAX_TURNS` | Turn cap for each autonomous worker task (`50`) |
| `KLAUSO_WEBHOOK_SECRET` | Required to sign requests to ambient mode. Also the default secret for signing outgoing webhooks |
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
| Ctrl+C during stream | Request a cooperative interruption. A stalled provider stream can delay it |
| Ctrl+C during tools | Cancel running subagents after their current turn; the interrupt reaches the model with the tool results |

## Optional LiteLLM gateway

LiteLLM lets Klauso use a provider such as Gemini through its Anthropic-compatible endpoint. The bundled [`litellm_config.yaml`](litellm_config.yaml) routes to Anthropic. For a Gemini setup, save this as a local LiteLLM config and export a [Gemini API key](https://aistudio.google.com/apikey) as `GEMINI_API_KEY` in the proxy terminal.

```yaml
model_list:
  - model_name: klauso-test
    litellm_params:
      model: gemini/gemini-3.1-flash-lite
      api_key: os.environ/GEMINI_API_KEY
general_settings:
  master_key: os.environ/LITELLM_MASTER_KEY
```

Generate a local gateway key in the proxy terminal and copy its value for Klauso.

```bash
export LITELLM_MASTER_KEY="sk-$(openssl rand -hex 24)"
printf '%s\n' "$LITELLM_MASTER_KEY"
```

Start the proxy in the same terminal.

```bash
uvx 'litellm[proxy]' --config /path/to/litellm-gemini.yaml --host 127.0.0.1 --port 4000
```

In the terminal where you run Klauso, set `ANTHROPIC_API_KEY` to that same local gateway key. Export the gateway URL, the model alias from the YAML, and the cache setting before launching from your workspace.

```bash
export ANTHROPIC_BASE_URL=http://127.0.0.1:4000
export MODEL_ID=klauso-test
export CACHE_MODE=off
klauso
```

Keep these session settings in the shell. Credential or gateway URL entries in an existing workspace `.env` can override the corresponding exports. [LiteLLM Gemini setup](https://docs.litellm.ai/docs/providers/gemini)

## Tests

```bash
python3 -m pip install -e ".[dev]"
python3 -m pytest tests/ -q
```

The suite runs without model API credentials. HTTP, webhook, and MCP integration tests open loopback listeners.

## Publishing to PyPI

See **[docs/PUBLISHING.md](docs/PUBLISHING.md)** for what credentials or PyPI settings are required. This repo includes **[.github/workflows/publish.yml](.github/workflows/publish.yml)** for **Trusted Publishing** (OIDC) when you publish a **GitHub Release**; configure the pending publisher on PyPI for your repository and workflow name first.

## ADR: Anthropic-native tool protocol

The harness uses the **Anthropic Python SDK** (`tool_use` / `tool_result`). Optional gateways may require `CACHE_MODE=off`.

## Ambient mode

`klauso ambient` runs with no REPL. A local endpoint takes signed task requests, autonomous workers claim them from the task board and run them, and each task event is posted to the webhooks in `config/webhooks.yaml`.

```bash
export KLAUSO_WEBHOOK_SECRET="$(openssl rand -hex 24)"
klauso ambient --workers 2            # listens on 127.0.0.1:8765
```

Set the same secret in the terminal that submits the task.

```bash
BODY='{"description":"Reply with ambient smoke test passed.","priority":"high"}'
SIG="sha256=$(printf '%s' "$BODY" | openssl dgst -sha256 -hmac "$KLAUSO_WEBHOOK_SECRET" -hex | sed 's/^.* //')"
curl -sS -X POST http://127.0.0.1:8765/tasks \
  -H "Content-Type: application/json" \
  -H "X-Klauso-Signature: $SIG" \
  --data-binary "$BODY"
```

| Route | Notes |
|-------|-------|
| `POST /tasks` | Body `{description, priority?, depends_on?}`, signed; returns `201 {id, status}` |
| `GET /tasks` | Task board; sign an empty body |
| `GET /health` | No signature |

Background agents (workers, teammates, subagents) follow `permissions.yaml` too. Nobody is there to answer `ask_user` rules, so those calls are denied.

## Outbound webhooks

Both the REPL and ambient mode send events to destinations in `config/webhooks.yaml`. For a local check, run `python examples/webhook_receiver.py 9000` from the repository in another terminal with the same `KLAUSO_WEBHOOK_SECRET` as Klauso. Configure this in your workspace and restart Klauso.

```yaml
webhooks:
  - url: http://127.0.0.1:9000/klauso
    events: [task_created, task_completed, task_failed]
    secret_env: KLAUSO_WEBHOOK_SECRET
```

`secret_env` names the environment variable holding the signing secret. Leaving out `events` subscribes the receiver to all five events: `task_created`, `task_claimed`, `task_completed`, `task_failed`, and `background_done`.

For a hosted smoke test, replace the URL with a unique [Webhook.site](https://webhook.site/) inbox URL and use a synthetic task. At the interactive prompt, ask Klauso to call `task_create` once with the description `Webhook smoke test`. Look for a JSON POST with `X-Klauso-Event: task_created`, the task ID and description in `data.task`, and `X-Klauso-Signature` when the secret is set. The receiver can verify the signature using the raw POST body and the shared secret. A free Webhook.site inbox is readable by anyone with its URL ID. [Webhook.site privacy FAQ](https://docs.webhook.site/faq.html#is-my-data-private)

Klauso attempts delivery up to three times on a separate thread and logs failed deliveries in `.agent_events.log`.
