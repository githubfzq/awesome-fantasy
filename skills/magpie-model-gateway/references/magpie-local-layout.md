# magpie local layout and file formats (verified on this machine)

Verified 2026-11-03 against magpie 0.1.1715 (Windows user `1data`).
From WSL, Windows paths are under `/mnt/c/Users/1data/`.

## Paths

```
/mnt/c/Users/1data/.config/magpie/          # config
    providers.json          # providers + groups + order
    plugin-providers.json   # plugin-backed providers (workbuddy-ai, zcode…)
    plugins.yml             # preset: all, settled: 1
    settings.json           # theme, lan, lanKey, updateEvery, chinaMirror…
    routing/2026-11-03.jsonl[.gz]   # per-request routing log
    masking/2026-11-03.jsonl        # masking rules log
    quota-history.json, quotas.json, usage.jsonl, logins.json, library.json

/mnt/c/Users/1data/.cache/magpie/
    agents-state.json       # agent catalogue + per-agent fields/options
    providers-state.json
    models.json             # big vendor model catalog (~6 MB)
    sessions.json, sessions-wsl.json
    plugin-market.json, plugin-npm.json, plugin-github.json
```

WSL side:
```
~/.config/magpie/wsl.json    # per-distro values: hermes.model, opencode.model, model, effort
~/.hermes/config.yaml        # providers.magpie: base_url http://127.0.0.1:3425/v1, api_key magpie
~/.config/opencode/opencode.jsonc
~/.omo/omo.jsonc             # oh-my-openagent roles, "[opencode]" object
~/.claude/settings.json      # ANTHROPIC_BASE_URL etc.
~/.codex/config.toml         # model_providers.magpie / openai_base_url
```

## providers.json shape

```json
{
  "providers": [
    {"id":"codex","name":"","key":"","proxy":"http://127.0.0.1:7899","models":[...],"pickedFrom":[...]},
    {"id":"deepseek","name":"DeepSeek","preset":"deepseek","key":"sk-…","chat":"https://api.deepseek.com/v1",
     "responses":"…","anthropic":"…","models":["deepseek-v4-flash","deepseek-v4-pro[1m]","deepseek-flash","deepseek-v4-pro"],
     "pickedFrom":[…],"catalog":"deepseek","website":"…","keysUrl":"…","off":false},
    {"id":"openrouter", "chat":"https://openrouter.ai/api/v1", "anthropic":"…", "decide":"…", "models":[…], "pickedFrom":[…]}
  ],
  "groups": [
    {"id":"auto-gpt-6-1-sol","name":"GPT-6.1-Sol",
     "members":["codex/gpt-6.1-sol","workbuddy-ai/gpt-6.1-sol"],"routing":"pace"}
  ],
  "order": ["codex","zcode","zhipu","minimax-cn","openrouter","bailian","xiaomi","deepseek","workbuddy","workbuddy-ai"]
}
```

Provider ids seen: codex, openrouter, bailian, minimax-cn, deepseek, zhipu, xiaomi,
workbuddy, workbuddy-ai, zcode, opencode-zen, typesafe.
Group ids seen: auto-gpt-6-1-sol, auto-gpt-6-astra, auto-gpt-6-sol, auto-gpt-6-luna,
auto-gpt-5-6-sol, auto-gpt-5-6-terra, auto-gpt-5-6-luna, auto-glm-5-3-flash,
auto-minimax-m3-1-flash.

## agents-state.json shape

`state.clients[]` — every drivable agent: `{"id":"dsh","name":"DeepSeek Harness","icon":"deepseek-color"}`.
Client ids include claude, claude-desktop, codex, gemini, opencode, omo, pi, hermes,
dsh, workbuddy, workbuddy-ai, zcode, qoder, crush, goose, cursor, reasonix, kimi, …

`state.agents[]` — per-agent config target:
```json
{"id":"hermes@wsl:Ubuntu-24.04","name":"Hermes Agent · WSL Ubuntu-24.04",
 "path":"\\\\wsl.localhost\\Ubuntu-24.04\\home\\reese\\.hermes\\config.yaml",
 "fields":[{"key":"model","label":"model","value":"magpie/codex/gpt-6.1-sol",
   "options":[{"value":"magpie/auto/gpt-6.1-sol","label":"GPT-6.1-Sol",
               "note":"routing group · via magpie","ref":"auto/gpt-6.1-sol",
               "icons":["codex-color","workbuddy-color"],"group":"Routing groups"}]}]}
```
`state.agents[].models` groups the offered options by provider ("Routing groups",
"Codex", "ZCode", …). `state.settings`, `state.profiles`, `state.catalog` also present.

## Routing log record shape (routing/YYYY-MM-DD.jsonl)

```json
{"seq":0,"id":1793155806649,"time":"2026-11-03T00:12:11+08:00",
 "agent":"codex","session":"01a19b2c-…",
 "usage":[{"provider":"codex","model":"gpt-6.1-sol","in":1592,"out":131,"cache_read":69376}],
 "model":"group/auto-gpt-6-1-sol","effort":"medium","provider":"codex",
 "group":{"id":"auto-gpt-6-1-sol","ref":"auto/gpt-6.1-sol","routing":"pace",
          "members":["codex/gpt-6.1-sol","workbuddy-ai/gpt-6.1-sol"]},
 "affinity":{"mode":"","turn":5,"last":"codex","lastTurn":1,"cacheRead":62720,"why":"cold"},
 "order":[{"id":"codex","provider":"codex","who":"…@gmail.com","kind":"account","model":"gpt-6.1-sol"}]}
```

## Gateway endpoints (http://127.0.0.1:3425)

Serves `/v1/chat/completions`, `/v1/responses`, `/v1/messages`, `/v1/systemone`,
`/v1/images/generations|edits`, `/v1/videos`, `/v1/embeddings`, `/v1/rerank`,
`/v1/audio/transcriptions|translations`, `/v1beta/models/*`.
Anything else under `/api/...` returns 404 with that list in the error body — the
list itself is a handy capability probe.

Local key: `Authorization: Bearer magpie`.

## 用量概览页 = 额度卡片视图（不是本地 token 报表）

「观测 → 用量 → 概览」的卡片来自额度探测，而不是 usage.jsonl 汇总：

- 数据源同一个：`GET http://127.0.0.1:3425/v1/magpie/quotas -H 'Authorization: Bearer magpie'`
  或 `magpie.exe quotas`（Windows exe 可直接从 WSL 跑）。返回每 provider 的
  `windows[]` / `balance` / `error` / `readAt`。
- 有额度读数（或有 error 条目）→ 生成卡片；provider 完全不在这份列表里 → 概览没有卡片，
  它在本地记录的 token 用量也不会出现在这一页。
- 所以「某 provider 在概览看不到用量」几乎总是额度读取问题，不是统计丢失。
  验证统计是否在：`magpie.exe usage 7d`（按 upstream provider keys / accounts 分组）。
- 典型额度故障：
  - `qwen-token-plan`: 额度要登录千问 AI 平台，access token 存在 `qianwen-auth.json`
    (`expires` 字段)；过期后卡片只显示「需要登录千问 AI 平台」，quota-history 停在过期时刻。
  - 插件型 provider（如 `agy-cli`）：额度由插件跑 CLI（`agy -p /usage`）读取，
    被 Google 拒（eligibility / 地区不可用）或令牌待续期时无 windows，
    条目可能整个消失（`createUsageReader` 返回空 window + error，magpie 有时不建卡片）。
  - provider 被 429（quota exhausted / balance insufficient）不会让卡片消失，只让数值满格。

## magpie CLI subcommands found in the binary

`magpie accounts|autostart|backup|claude-code|claude-tui-helper|codex-relay|cpu|daemon|gateway-key|
goroutines|heap|log|plugin|quota|rename|restore|rm|save|sessions|settings|statusline|uninstall|update|usage|use`
plus `magpie model …`, `magpie provider …`, `magpie group …`, `magpie search …`.
`magpie use <name>` applies a profile.
