# Example: migrating MCP servers between agent CLIs (secrets redacted)

Task: "What MCP servers are installed? Are fewer configured in Hermes than in
the source agent? If so, add the missing ones to Hermes."

The names below are generic placeholders. Use the source config as the
inventory; never copy tokens into transcripts or logs.

## 1. Compare

```bash
hermes mcp list                      # configured servers
# source of truth: source agent config (JSONC — strip // comments before json.loads)
cat ~/.config/opencode/opencode.jsonc
```

Example inventory: 5 servers in the source agent, 0 in Hermes → migrate all 5.

| source name     | type   | source detail |
|-----------------|--------|---------------|
| stdio-tool      | local  | `npx -y <package>` + env vars |
| search-api      | remote | HTTPS MCP endpoint, Bearer token |
| reader-api      | remote | HTTPS MCP endpoint, same token |
| docs-api        | remote | HTTPS MCP endpoint, same token |
| context-service | remote | HTTPS MCP endpoint, separate token |

## 2. Read the CLI surface first

```bash
hermes mcp add --help   # flags: --url, --command, --args (LAST option),
                        # --env [K=V ...], --auth {oauth,header}, --connect-timeout
hermes mcp --help       # add/remove/list/test/configure/catalog/install/serve
```

## 3. Stdio server (worked first try — but needs a TTY answer)

```bash
hermes mcp add stdio-tool --command npx \
  --env API_KEY=... SOME_MODE=value --args -y <package>
# → connects, discovers tools, then blocks on:
#   "Enable all N tools? [Y/n/select]:"
```
Non-interactive: `yes | hermes mcp add ...` (safe here — no token prompt for stdio).

## 4. HTTP + auth — the trap, then the fix

First attempt (WRONG):
```bash
yes | hermes mcp add search-api --url https://.../mcp --auth header
```
Prompts fired: "Does this server require authentication?" consumed a `y`,
then "API key / Bearer token" consumed the NEXT `y` → `.env` got
`MCP_SEARCH_API_API_KEY=y` → probe 401 → server saved **disabled**.

Fix — pre-seed the env keys, then `yes |` is safe (token prompt skipped):
```python
# run with hermes' own venv python so save_env_value lands in the right .env
import sys; sys.path.insert(0, "$HERMES_HOME/hermes-agent")
from hermes_cli.config import save_env_value
# key names derived as: MCP_<NAME uppercased, non-alnum→_>_API_KEY
for k in ["MCP_SEARCH_API_API_KEY", "MCP_READER_API_API_KEY",
          "MCP_DOCS_API_API_KEY", "MCP_CONTEXT_SERVICE_API_KEY"]:
    save_env_value(k, tokens_from_source_config[k])
```
(Feed tokens programmatically from the source config; never echo them to output.)

Then per server:
```bash
yes | hermes mcp add search-api  --url https://.../mcp --auth header
yes | hermes mcp add reader-api  --url https://.../mcp --auth header
yes | hermes mcp add docs-api    --url https://.../mcp --auth header
yes | hermes mcp add context-service --url https://.../mcp --auth header
```
Each: "auth? → y", "key already configured ✓", connect, "Enable all? → y",
Saved enabled.

Note: the failed first attempt saved the server disabled — re-running
`hermes mcp add <same name>` overwrites and re-enables; no need to `remove` first.

## 5. Verify (all three)

```bash
hermes mcp list                 # every server enabled
for n in stdio-tool search-api reader-api docs-api context-service; do
  hermes mcp test "$n"          # live probe + tool list per server
done
```
Assert count == source count (5 == 5).

## 6. Tell the user

MCP tools load at Hermes startup → new session required before
`mcp__<server>__<tool>` names appear.

## Outcome

5/5 servers migrated, all enabled, all tested. Some Hermes releases also
provide an agent-config importer with MCP migration support; check the current
`hermes import` surface before hand-migrating next time.
