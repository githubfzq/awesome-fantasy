---
name: magpie-model-gateway
description: "Route coding agents through the magpie model gateway."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [magpie, gateway, providers, routing, coding-agents, wsl]
    related_skills: [opencode, claude-code, codex, hermes-agent]
---

# magpie as a multi-provider model gateway

magpie is a Windows GUI app (Go + Wails) that sits in front of many model vendors
(Codex, WorkBuddy, ZCode, Zhipu/GLM, MiniMax, Xiaomi MiMo, DeepSeek, OpenRouter,
OpenCode Zen, Bailian, TypeSafe…) and serves them to ~70 coding agents through a
local HTTP gateway. Hermes, OpenCode, Claude Code, Codex CLI, OMO, Pi and others
all point at it as if it were an OpenAI-compatible endpoint.

Use this skill when the user asks:
- can magpie serve X to agent Y / change Y's provider,
- which provider actually served a request,
- how to add an agent to magpie, or how magpie writes an agent's config,
- why an agent still uses its own vendor instead of magpie,
- 某个渠道/账号明明还有余额（永久积分、充值额度）却不被 magpie 使用（被"冷藏"），
  或问某个供应商插件"是不是逻辑有问题"——先分清是上游真拒绝、还是 magpie 根据插件上报的
  额度窗口把账号判成了"已用尽"（见下节）。
- 第三方供应商插件（providers-hub 之类）为什么登录成功却显示"未配置"、额度卡为什么读不到数、
  某个选项该在哪配。

## Key local paths (Windows user profile; from WSL prefix /mnt/c/Users/<user>)

| What | Path |
|---|---|
| magpie config dir | `%USERPROFILE%\.config\magpie\` — `providers.json` (providers + `groups` + `order`), `settings.json`, `plugin-providers.json`, `plugins.yml`, `quota*/` |
| magpie cache/state | `%USERPROFILE%\.cache\magpie\` — `agents-state.json` (**the agent catalogue**), `providers-state.json`, `models.json`, `sessions*.json` |
| routing log | `%USERPROFILE%\.config\magpie\routing\YYYY-MM-DD.jsonl[.gz]` — one JSON per request: requested model, group members, order, served provider/model |
| magpie binary | `AppData\Local\Programs\magpie\magpie.exe` (CLI), `AppData\Local\magpie\` (state), `AppData\Roaming\magpie-windows-amd64.exe` |
| 已装插件 | `%USERPROFILE%\.config\magpie\plugins\` — `package.json` (specs) + `node_modules/<pkg>/` (**插件源码可直接读**：README.md、`src/*.mjs`) |
| gateway | `http://127.0.0.1:3425/v1` (chat/completions, responses, messages, systemone, images, embeddings, rerank, audio) |
| WSL mirror of per-agent state | `~/.config/magpie/wsl.json` (model per distro), `~/.hermes/config.yaml` (`providers.magpie`) |

`agents-state.json` → `state.clients[]` lists every agent magpie can drive
(`id`, `name`, `icon`), e.g. `dsh` = "DeepSeek Harness". `state.agents[]` lists each
agent's config path and the model options magpie offers for it.

## Provider / model selection

- A model id is `<provider>/<model>` inside magpie (`deepseek/deepseek-v4-pro`,
  `codex/gpt-6.1-sol`); agents often prefix it (`magpie/auto/gpt-6.1-sol`).
- `auto/<name>` ids are **routing groups**: `providers.json.groups[]` gives their
  `members` (upstream provider/model pairs) and a `routing` mode (`pace`).
  Prefer `auto/` groups for this user — they fail over automatically when one
  upstream's quota dies. Named upstream ids pin you to one vendor.
- `providers.json.order` = provider preference order; `providers[].off` = disabled.
- Model lists served by the gateway: `curl -s http://127.0.0.1:3425/v1/models -H 'Authorization: Bearer <key>'`
  (key is `magpie` for the local install). Do not guess ids — read them from here.

## 第三方供应商插件与插件 options

一个 npm 插件包可以注册**多个供应商 id**（`magpie-providers-hub` 注册 `hub-qiniu`、
`hub-astudio`…）。CLI 里认的 **plugin 名是包名**，provider id 只出现在模型 id 和
`magpie plugin login <provider>` 里：

```bash
M=/mnt/c/Users/1data/AppData/Local/Programs/magpie/magpie.exe
"$M" plugin options magpie-providers-hub                 # 读现值
"$M" plugin options magpie-providers-hub '{"k":"v"}'    # 写（整体替换）
"$M" plugin options magpie-providers-hub off             # 清空
"$M" plugin off magpie-providers-hub && "$M" plugin on magpie-providers-hub   # 生效
```

规则与坑：

- **插件 README 常不写 option 键名**，键名只活在 `src/*.mjs` 与额度卡文案里。用户贴出卡片
  原文（如 `未配 AK/SK，读不到额度（options.qiniuAccessKey / qiniuSecretKey）`）时，先从
  文案拿到键名，再去 `plugins/node_modules/<pkg>/src/` 里读它怎么被消费，别猜。
- **写入是整体替换，不合并**：先读现值，把要保留的键一起写回。options 是插件级共享对象 ——
  同包所有供应商共用一个 `options`（改一个渠道会连带影响同包其它渠道）。
- **保存后不即时生效**：options 在供应商工厂实例化时读入，必须 `plugin off` + `plugin on`
  该包（GUI 等价：设置 → 插件 → 关掉再打开）才会被读到。
- 存储位置：`plugins.json` 里该 spec 条目的 `options` 字段（明文，凭据会以明文落盘 ——
  告知用户这一点）。
- 验证 option 语义（替换/清空）后**用 `off` 还原**，别把测试键留在用户的 plugins.json。
- "额度卡显示未配置"通常**不是故障**：插件把可选凭据（AK/SK 之类）设计成 options，
  没配就只报登录状态；先读 src 确认设计意图，再决定是否让用户填。

## 额度窗口 → 账号路由可用性（插件上报决定账号会不会被"冷藏"）

magpie 不给某个账号发请求，常常不是上游拒绝，而是 **magpie 宿主按插件 `usage()` 上报的
窗口把账号判成了"已用尽"**。诊断这类问题、或写/改插件时，记这几条：

- 插件 `usage()` 返回一组窗口（`name` / `used`(百分比) / `span`+`resetsAt`(周期窗) /
  `amount`+`limit`+`unit`(按量窗) / `aside`）。magpie 综合它们得到账号级 `used`；
  **只要有一个非 `aside` 的窗口读到 100%，整个账号就被判"used up 直到该窗口 renews"**，
  请求转给别的账号/组/兜底。`aside: true` 的语义是 **"用完了不代表账号停用"** ——
  多池渠道（一个池空了另一个池接着服务）必须给"会先空的那个池"打 `aside`，否则账号被冷藏。
- `smart`（默认）路由 = "有富余额度的订阅中，最先 renews 的优先"；`magpie group <id>` 看组
  成员与各子组 routing。
- 读路由日志判"为什么它没被用"：`routing/YYYY-MM-DD.jsonl` 里该账号的 order 条目看
  `used` / `usedWindow` / `usedRenews` / `due`（`due` = 被冷藏到何时）、`pace`、`rest`，
  以及顶层 `tries`（本轮是否真的试过它）。日志 `time` 是本地时间，与 `quota-history.json` 对时用。
- **写插件时 `used` 必须按真实消耗算**（`used` 是路由排序输入）：硬编码 `used: 0` = "满额"，
  会把真正烧穿的账号排到队首继续接活。百分比窗口的分母（如每日额度 5000）**不要硬编码**，
  能读到真值就读真值。

目录/命令细节与已踩过的渠道（含 Loomy 双积分池）见 `references/magpie-provider-plugins.md`。

## How magpie drives an agent (general pattern)

magpie **writes the agent's own config file** so the agent calls the magpie gateway,
and the gateway then routes to whichever provider the user picked. So "changing the
provider for agent Y" = pick a model in magpie's Agents page → Apply → magpie rewrites
Y's config → restart Y's sessions.

Per-agent config locations magpie writes (from `agents-state.json`):
Claude Code `~/.claude/settings.json` (`ANTHROPIC_BASE_URL`/`ANTHROPIC_AUTH_TOKEN`),
Codex `~/.codex/config.toml` (`model_providers.magpie`, `openai_base_url`),
OpenCode `~/.config/opencode/opencode.jsonc`, OMO `~/.omo/omo.jsonc`,
Hermes `~/.hermes/config.yaml`, Pi `~/.pi/agent/settings.json`,
DeepSeek Harness `~/.dsh/settings.yaml`, WorkBuddy/ZCode `~/.workbuddy/models.json`.

Typical overwrite traps (worth checking before blaming magpie):
- the agent's own config sets its vendor endpoint/key → it wins over magpie
  (e.g. dsh: clear the DeepSeek endpoint in dsh's Models page);
- the agent reads config only at startup → old sessions keep the old model
  (use `/model` or restart the session);
- magpie's model list is empty for that agent → magpie writes nothing
  ("has no models to write").

## Verifying which upstream actually served a request

1. `curl -s http://127.0.0.1:3425/v1/models -H 'Authorization: Bearer magpie'` — ids exist.
2. Read the routing log for the request:
   `%USERPROFILE%\.config\magpie\routing\YYYY-MM-DD.jsonl` → `requested`, `provider`,
   `model`, `served`, `group.members`, `order`.
3. Usage per agent/model: `magpie usage`, `magpie quotas`, or the Usage page.

A successful agent reply is NOT proof of routing — confirm the served provider in
the routing log.

## When magpie's docs are unavailable: reverse the binary

magpie ships as a single Go binary with no public source. To answer "does magpie
support X for agent Y", grep the binary's strings (see `scripts/magpie_strings_probe.sh`):

```
strings -n 4 magpie-windows-amd64.exe > /tmp/mp.strings
grep -i -o "DeepSeek Harness.\{0,200\}" /tmp/mp.strings | sort -u
```

Useful markers to look for: `<agent> starts on magpie`, `writing <agent>'s route again in %s`,
`<agent> has no models to write`, `x-<agent>-session-id` (gateway headers),
`- id: <provider> # magpie` (config ids magpie writes), `models.providers.magpie.*`.

Pitfalls when doing this:
- `strings` output of a 79 MB Go binary is huge → always redirect to a file first,
  then grep the file. Do NOT grep the binary with a huge inline regex.
- Run big regexes as `grep -o -E ".{0,200}needle.{0,200}" /tmp/mp.strings`, not with a
  2000-char pattern inline — Hermes may block oversized inline payloads.
- Go string tables concatenate unrelated literals; treat nearby matches as hints,
  not as one message.
- Quote exact user-supplied identifiers verbatim; never "normalize" a model id.

## Notes specific to DeepSeek Harness (dsh)

- magpie's dsh connector writes `~/.dsh/settings.yaml` (Windows: `%USERPROFILE%\.dsh\`),
  with entries like `- id: llm-deepseek` / `llm-pi-ai`, `baseURL`, `apiKey`, `models`.
- magpie's gateway tags dsh traffic with `x-deepseek-harness-session-id` and
  `x-deepseek-harness-compact`.
- dsh's effort must be one magpie knows, else: "DeepSeek Harness takes an effort of %s, not %q".
- dsh's web search can go through magpie, but needs a provider in magpie that searches
  by itself (DeepSeek/Claude/Codex) or a configured search API.
- Routing dsh to WorkBuddy needs the magpie plugin to rewrite dsh's identity line
  (WorkBuddy rejects it as an "unapproved channel"); the plugin handles this.

## 七牛云（providers-hub 的 hub-qiniu）：AK/SK 与用量端点

- 记费的两套凭据：`sk-` API Key 只调模型；读「今日已用」要**另一对** 40 位 AK/SK
  （控制台 `portal.qiniu.com/developer/user/key`），且只能走**插件 options**，不在登录问项里。
- 插件名是**包名** `magpie-providers-hub`，不是 provider id `hub-qiniu`
  （`magpie plugin options hub-qiniu` → `no plugin "hub-qiniu"`；README 里的 `hub-astudio` 示例同样不成立）：
  `magpie plugin options magpie-providers-hub '{"qiniuAccessKey":"…","qiniuSecretKey":"…"}'`
- `plugin options` 是**整体替换**，先读现值再合并；options 落在 `~/.config/magpie/plugins.json` 的
  `plugins[].options`（明文）。改完 `magpie plugin off/on magpie-providers-hub` 才生效
  （options 在供应商工厂实例化时读入）。
- 七牛**没有剩余额度接口**，AK/SK 只给已用量。卡上不出百分比是对的；要百分比必须自己声明
  `qiniuDailyQuota`（或 `qiniuActivityTier`，2026-11-30 已截止）。声明档位时默认只统计 id 含 `-free`
  的模型，付费模型的量会被过滤掉（想全算就 `"qiniuUsageModel":""`）。
- 0.13.10 及更早的用量读取指向**已下线的** `api.qiniu.com/ai/inapi/v3/stat/new`（现在 404
  page not found）⇒ 配好 AK/SK 也只有「读不到用量：用量接口返回 HTTP 404」。现役接口：
  `GET https://api.qnaigc.com/v3/stat/usage?granularity=day&start=…&end=…`（RFC3339，AK/SK 签名），
  响应把模型包在 `data[].models[]` 里、单位是 `unit:"kToken"`（要 ×1000）。
  - 本地热修补丁存档：`~/projects/magpie-providers-hub`（分支 `local/qiniu-usage-v3-points`，基于 0.13.10
  main；fork `githubfzq/magpie-providers-hub`，上游 PR **#27**）+ `~/scripts/magpie-hub-qiniu-patch/{0001-qiniu-usage-v3-points.patch,qiniu-usage-v3-points.diff}`。
  `magpie plugin update` 覆盖后：`cp ~/projects/magpie-providers-hub/src/qiniu.mjs <magpie 配置目录>/plugins/node_modules/magpie-providers-hub/src/qiniu.mjs` 再 `plugin off/on` 即恢复。
    该补丁除修端点外，还把 usage() 换成**积分口径**：options `qiniuPlanPoints`（月度总额，默认 2000 万）
    + `qiniuPlanKey`（订阅 key 名，默认 `default-plan`）；积分 = tokens × 刊例价(¥/token) / ¥0.000004，
    数据来自 cost 接口 + `/v1/market/models` 的 `pricing_rules_v2.details_v2`（6h 缓存），
    卡片出「今日 N 积分（M token）」+「本月已用 X / 共 2000 万 积分（p%）」。没有订阅时不带限额，
    只报「本月已用」。magpie 只回显 name/used/display/resetsAt，`limit`/`amount` 会被丢弃 → 数字写进 display。
- 验证不靠 GUI，也不靠 `plugin options` 回显：`magpie accounts --json` 看 `agent: hub-qiniu` 的
  `windows[0].display`（应为「今日已用 N」）；离线校验签名可 import `src/qiniu.mjs` 的
  `qiniuSignToken` 自己发一次 GET。
- **token ≠ 控制台「积分」**：企业订阅按 `积分 = token × (模型刊例价 / ¥0.004 每千 token)` 扣，
  所以官网 1330 积分对接口 520 token 是正常的（1 积分 = ¥0.000004 刊例价），别拿两个数直接比。
- AK/SK 可用的三个只读接口（都在 `api.qnaigc.com`，`Authorization: Qiniu <ak>:<sig>`）：
  `/v3/stat/usage?granularity=day&start=&end=`（token，按 key 分组）、
  `/v3/stat/usage/apikey/cost?type=day|week|month`（金额，按 key 分组，可折算已用积分）、
  `/v1/apikey/quota/<sk-key>`（只返回**自设**限额，没设过就是 `NOT_FOUND`）。
  **没有**任何接口返回订阅包的总额/剩余；`/inapi/v3/apikeys`（带 totalTokens+quota）在本机出口 IP
  被 403 `Your IP address is not allowed`、在 `api.qiniu.com` 上已 404。订阅余额只能看控制台【我的订阅】。
  API Key 名与套餐的对应关系看 cost 接口的 `data[].name`（如 `default` / `default-plan`）。

## Related files

- `references/magpie-provider-plugins.md` — 第三方供应商插件（providers-hub）：渠道清单、
  装/重载命令、七牛云等渠道的凭据分工与额度口径、其它渠道的签到开关。
- `references/magpie-local-layout.md` — full path table + JSON shapes of
  providers.json / agents-state.json / routing log, with field names.
- `scripts/magpie_strings_probe.sh` — dump & grep magpie binary strings offline.
