---
name: mcp-servers
description: "Configure and migrate MCP servers across agent CLIs."
version: 1.1.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [mcp, configuration, migration, auth, hermes, opencode]
    related_skills: [hermes-agent, opencode, claude-code, codex]
---

# MCP Server Configuration & Migration

Everything needed to add MCP servers to an agent CLI, migrate a server set
between agents, and verify the result — with the interactive-prompt and auth
gotchas that make naive non-interactive attempts silently produce broken config.

## When to Use

- "Add MCP server X to Hermes / configure MCP in <tool>"
- "What MCP servers does <tool> have? Are they missing in <other tool>?"
- Fixing MCP auth failures (401), disabled servers, or tools not appearing
- Migrating a whole MCP set (e.g. opencode → Hermes)

## Where MCP config lives

| Tool      | Config file | Shape |
|-----------|-------------|-------|
| Hermes    | `~/.hermes/config.yaml` → `mcp_servers:` + secrets in `~/.hermes/.env` | `name: {command/args/env | url/headers, enabled, tools}` |
| opencode  | `~/.config/opencode/opencode.jsonc` → `"mcp"` block (JSONC — see pitfall 7 before parsing) | `name: {type: local\|remote, command[]/environment | url/headers, enabled}` |

Mapping opencode → Hermes:
- `type: local` + `command: ["npx","-y","pkg"]` → `command: npx`, `args: [-y, pkg]`
- `type: local` + `environment: {K: V}` → `env: {K: V}`
- `type: remote` + `url` + `headers.Authorization: "Bearer <tok>"` → `url` + header template + token in `.env` (see auth below)
- `enabled` maps 1:1 (Hermes key: `enabled`)

## Hermes: the working recipes

Full walkthrough (compare → migrate → verify) with a sanitized transcript:
`references/opencode-to-hermes-migration.md`.

### Stdio server

```bash
# --args MUST be the last option; --env takes KEY=VALUE pairs before it
hermes mcp add NAME --command npx --env SOME_KEY=val --args -y some-mcp-server
```
Ends with an interactive `Enable all N tools? [Y/n/select]` prompt — pipe input
(see pitfalls) or answer in a TTY.

### HTTP server without auth

For local/unauthenticated HTTP MCP endpoints (e.g. a local gateway), **never** pipe `yes |` — it answers `Y` to `Does this server require authentication? [Y/n]` and enters the token prompt. Probe first or pipe `n` then `Y`:

```bash
printf "n\nY\n" | hermes mcp add NAME --url http://127.0.0.1:PORT/mcp/path
hermes mcp list && hermes mcp test NAME
```

### HTTP server with Bearer auth (the pattern that doesn't blow up)

Hermes stores **no raw token in config.yaml**. It stores an interpolation
template `Authorization: Bearer ${MCP_<NAME>_API_KEY}` and keeps the real
token in `~/.hermes/.env` under that key.

Env key derivation (from `hermes_cli/mcp_config.py::_env_key_for_server`):
`MCP_` + server name uppercased with every non-`[A-Za-z0-9_]` char → `_` + `_API_KEY`.
So a server named `search-api` maps to `MCP_SEARCH_API_API_KEY`; the rule is generic.

Safe non-interactive sequence:

```bash
# 1. Pre-write the token into ~/.hermes/.env FIRST, using Hermes' own writer:
#    (use hermes' venv python; script writes without echoing the secret)
#    from hermes_cli.config import save_env_value
#    save_env_value("MCP_SEARCH_API_API_KEY", token)
#    sys.path: $HERMES_HOME/hermes-agent  (e.g. /home/<user>/.hermes/hermes-agent)
#    venv python: $HERMES_HOME/hermes-agent/venv/bin/python

# 2. Add — env key already set, so it skips the token prompt:
yes | hermes mcp add NAME --url https://example.com/mcp --auth header

# 3. Verify
hermes mcp list
hermes mcp test NAME
```

`hermes mcp add` prompt sequence for HTTP servers:
1. `Does this server require authentication? [Y/n]` → Y
2. (only if env key MISSING) `API key / Bearer token` → **this is where
   blind `yes |` gets eaten as the token — see pitfall 1**
3. connects + probes tools
4. `Enable all N tools? [Y/n/select]` → Y

If the probe fails (e.g. 401) it asks `Save config anyway (you can test later)?`
→ saves the server **disabled**; fix auth then `hermes mcp test NAME`.

## Pitfalls

1. **Never pipe `yes |` into `hermes mcp add --auth header` before the env key
   exists.** The auth-confirm prompt AND the token prompt consume the same pipe:
   the literal string `y` gets saved as the API key
   (`MCP_..._API_KEY=y` in `.ENV`), the probe 401s, and you end up with a
   disabled server. Pre-set the env key first (recipe above); then `yes |`
   is safe because the token prompt is skipped entirely.
2. **`--args` must be the last option** of `hermes mcp add` (argparse
   REMAINDER-style). Anything after it is swallowed as args.
3. **Secret redaction masks header/token values in tool output** — a grep of
   config.yaml may show `Bearer ${MCP_...KEY}` while the stored value is the
   full `${MCP_..._API_KEY}`. Don't "repair" what you can't see;
   confirm behavior with `hermes mcp test`, not by reading back the value.
4. **Never hand-edit `config.yaml`** to add MCP servers (Hermes invariant —
   a stray indent can break the live gateway). Use `hermes mcp add`; write
   secrets via `hermes_cli.config.save_env_value`, not by editing `.env` by
   hand when avoidable.
5. **MCP tools load at Hermes startup** — after configuring, tools appear
   in a NEW session or after running `/reload-mcp` in an open session; don't
   debug "tools missing" in the current process. If the current agent must
   exercise a newly added HTTP MCP server immediately without restarting,
   call its endpoint directly via Streamable HTTP JSON-RPC (`initialize` →
   `Mcp-Session-Id` → `tools/call`).
6. `hermes mcp add` needs a TTY for its prompts when run interactively; in
   scripts/agents pipe answers (`yes | ...`) — but only per pitfall 1.
7. **Never strip JSONC comments with a regex.** `re.sub(r"//.*", "", text)`
   also deletes the `//` inside string values, so every `https://…` URL in
   the file becomes `https:` and `json.loads` dies with
   `Invalid control character`. Strip comments only outside string literals —
   track the quote state and skip `//` and `/* */` only when not inside a
   string. Symptom of the naive approach is a parse error at a line that
   contains a URL, not at a comment.
8. **Hermes MCP tool names use a double underscore**: `mcp__<server>__<tool>`
   (e.g. `mcp__search_api__search`). Single-underscore
   `mcp_<server>_<tool>` is the wrong shape — a server whose name contains an
   underscore (`web_search_prime`) makes the single-underscore form ambiguous.

## Verification (always do all three)

```bash
hermes mcp list              # every server ✓ enabled, transport + tool counts
hermes mcp test <name>       # live connect + tool discovery per server
# then, in-session: confirm tools registered as mcp__<name>__<tool>
```

`hermes mcp test` proves the server connects and lists its tools; it does NOT
prove a tool call succeeds. A server can pass `test` and still fail at call
time (an upstream `-500` from one tool while its siblings work). Call one
tool per server for real before declaring the set healthy — a discovered tool
count is not an execution proof.

For a migration, assert the count: configured servers in Hermes == servers
in the source config (minus deliberately skipped ones — say which you skipped).

## Overlap note

The bundled `hermes-agent` skill's `references/native-mcp.md` covers the
Hermes MCP config schema, transports, sampling, and security model. This
skill covers what that reference does NOT: non-interactive/TTY prompting,
the bearer env-var auth flow, migration between tools, and verification
rituals. If the two drift, the bundled reference owns schema facts; this
skill owns workflows.
