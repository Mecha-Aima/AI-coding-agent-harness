# Configuration

YAML files are loaded from **`klauso.core.settings.CONFIG_DIR`**: by default `<workspace>/config/` after Klauso seeds missing files from `klauso.resources`. Override with **`KLAUSO_CONFIG_DIR`** or `klauso --config-dir`.

## `permissions.yaml`

Rule-based gating for tool invocations. Patterns are **Python regex** strings matched against a derived check string (not raw JSON):

| Tool family | String matched |
|-------------|----------------|
| `bash`, `bash_background` | Shell command |
| `read`, `write`, `revert` | File path |
| `grep` | Synthetic `grep <pattern> <path> recursive=…` |
| `glob` | Glob pattern |
| Other / MCP | First input value (stringified) |

**Evaluation order:** `always_deny` → `always_allow` → `ask_user` (interactive `y/N` for the lead agent; denied for workers, teammates and subagents, which have nobody to ask) → default allow.

Destructive patterns belong in **`always_deny`**. Read-only **`git`** commands use explicit **`always_allow`** rules; any other **`git`** command matches **`ask_user`**. Dangerous fragments are also blocked inside `klauso.tools.builtin` for `bash`.

## `mcp_config.yaml`

Declares MCP servers. Each entry under `servers` can include:

| Field | Notes |
|-------|--------|
| `name` | Logical server name; tools become `mcp__<name>__<tool>` |
| `transport` | `stdio` (default), `http` (streamable HTTP) or `sse` |
| `command` / `args` | Spawn line for a `stdio` server |
| `url` | Endpoint for `http` or `sse`, e.g. `https://example.com/mcp` |
| `headers` | Optional request headers for `http` or `sse`; `${VAR}` is filled from the environment |

The harness opens **all** configured servers inside one `AsyncExitStack` for the lifetime of the CLI `amain()` coroutine, so teardown stays in the same asyncio task (avoids cancel-scope issues with anyio).

**Requirements:** `mcp` is a dependency of the `klauso` package. External binaries such as `npx` must exist on `PATH` for the default filesystem and GitHub servers.

Default Klauso resources include **filesystem** and **GitHub** servers; add more entries under `servers:` for other local or remote MCP servers.

## `webhooks.yaml`

Outbound webhooks for task and background-job events, used by the REPL and by `klauso ambient`.

```yaml
webhooks:
  - url: http://127.0.0.1:9000/klauso
    events: [task_completed, task_failed]   # leave out for every event
    secret_env: KLAUSO_WEBHOOK_SECRET        # env var holding the signing secret
```

Events: `task_created`, `task_claimed`, `task_completed`, `task_failed`, `background_done`. When the secret is set, each POST carries `X-Klauso-Signature: sha256=<HMAC-SHA256 of the body>`. Failed deliveries are retried three times and then written to `.agent_events.log`.
