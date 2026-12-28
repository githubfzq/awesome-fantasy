# magpie 的记忆（memory）能力与扩展点调研结论

调研日期 2026-11，源码基线 `/tmp/magpie-src` @694f4a6（上游 github.com/yetone/magpie）。
适用问题："magpie 有没有管理 memory 的功能？" —— 结论与证据。

## 一句话结论

magpie **没有内置的记忆子系统**。它是模型网关/路由层，不存用户记忆，
不做记忆抽取、检索、合并。功能上与 "memory" 相关的只有三类，且都不是存储。

## 源码中的三类"memory 相关但非记忆存储"的东西

1. **Codex 记忆模型路由**（唯一直接叫 memory 的官方功能）
   - `internal/agent/codex.go`：Codex 的 `[memories] extract_model` /
     `consolidation_model` 可在 magpie Settings 里指定用哪个 magpie 模型；
     未设置时跟随"该对话上一次使用的模型"。
   - `internal/gateway/codex_memory.go`：`codexMemoryStandIn` / `codexLeads` /
     `codexFollowTo` —— 记忆调用按父线程的上一轮模型路由。
   - Routing 页把只含记忆请求的后台 worker 显示为"后台记忆整理"（issue #753）。
   - 性质：magpie 只选路由，记忆仍由 Codex 自己存。

2. **Library → Instructions**（最接近"持久记忆"的官方能力）
   - `library.json` + `library/instruction-sets/`：把静态文本写进各 agent 的
     `CLAUDE.md` / `AGENTS.md`，magpie 部分夹在两行 marker 之间，可多套切换；
     也可保存在 `~/.agents/AGENTS.md`。
   - 手写、静态、全局注入；magpie 不做自动抽取。
   - 同一 Library 还管 MCP servers / Skills / Hooks / Subagents —— 外部记忆服务
     可以走 MCP 挂进来。

3. **被代理的第三方记忆功能**（magpie 只读或只配模型）
   - Claude Code 的 auto memory：magpie 文档只有一处 "Auto memory is off"，
     指 magpie 自己调 Claude Code 跑任务时禁用了它，不影响用户自己的 Claude Code。
   - omp 的 `role("memory","memory","memory",true)`（`internal/agent/omp.go`）：
     一个子代理角色，magpie 只给它配模型。
   - Alma 的 `memory.enabled`：Alma 应用自己的开关（`internal/agent/alma.go`）。

## 真正做记忆的两条官方扩展路径

### A. 异步网关钩子（做"自动召回 + 自动沉淀"的首选）
   - 契约文档：`docs/subsystems/gateway-request-hooks.md`
   - `onRequest(body, ctx)` 在路由前注入上下文；`onResponse(reply, ctx)` 在回复
     完成后捕获（best-effort，失败不阻塞请求）。
   - 插件声明：`package.json` 里 `"magpie": {"hooks": "./context.hooks.ts"}`，
     或用 `magpie plugin add` 装 `*.hooks.js/.mjs/.ts/.mts`。
   - ctx 可用字段：`protocol, model, stream, path, origin, agent, session, cwd,
     query, options, state, AbortSignal, report(code, bytes)`；
     headers 与客户端凭据不转发给钩子。
   - 官方文档点名的同类集成范例：PowerContext（召回 `/v1/context/prepare`，
     捕获 `/v1/sources/content`）。
   - 坑：magpie 默认 hook 超时 1000ms，社区插件普遍要求给插件配
     `gatewayTimeoutMs >= 3000`（`min(timeoutMs, gatewayTimeoutMs-200)`）。
   - 坑：magpie **自己发起的请求不走钩子**（compaction、标题生成、System One
     分类器、search、vision 走 `serve` 直连）——见 issue #4847。捕获侧要自己兜底。

### B. MCP Hub（把记忆服务以工具形式暴露）
   - `/mcp/magpie/hub`（Library 全部 MCP server 合成一个）与
     `/mcp/magpie/hub/{agent}`（按 agent 勾选的合成），需打开
     Library → MCP → MCP router 开关。
   - 也可在 Library 里直接加任意 memory MCP server。
   - 缺点（issue #4815 原话）：仍需 agent 主动调用工具，不如网关钩子自动。

### 插件工具面（另一个通用扩展点）
   - `docs/subsystems/plugin-tools.md`：社区插件（OpenCode plugin / npm 包）可用
     `tool` hook 定义工具，magpie 以 MCP server 形式在 `/mcp/magpie/tools`
     提供给所有 agent，工具名 `<plugin>_<tool>`。

## 社区已有的 memory 集成（截至调研时存在）

| 名称 | 来源 | 说明 |
|---|---|---|
| Respire | npm `@rsrsai/magpie`，github.com/risense-ai/respire-magpie | 每轮自动召回政策+正文，每回合自动存日记并提炼决定/方法/教训；中文社区最完整 |
| OpenViking | github.com/MengXiangxi/magpie-openviking | 走异步 hook：recall（`/api/v1/search/search` mode=context）+ 可选 capture；README 声明 recall 已实测、capture 未真机验收 |
| deja-vu | github.com/vshulcz/deja-vu | 独立项目，本地索引 Claude Code/Codex/Cursor 等 40+ agent 会话历史，不依赖 LLM，可经 MCP/hook 接入 |
| centricmem | github.com/zeyu-j/centricmem-skill | 纯 .md 卡片式共享记忆，MCP 提供给 Claude Code/Codex/Hermes 等 |

## 官方请求侧现状与缺口

- Issue #4815「Hindsight gateway memory integration across agents」
  (2026-11-01 开，仍 open)：PowerContext / Nowledge Mem / Aelios / Respire
  目前都是社区插件，官方无内置 gateway memory 集成。用户诉求正是
  "一个自托管记忆库跨 Codex / Claude Code / Hermes 共用，跨 harness 携带经验"，
  并要求召回自动注入、捕获需显式开启、保留 agent/session 溯源、失败不阻塞请求。
- Issue #4847：magpie 自请求不触发 hook（上面 A 的坑）。
- Issue #4765：Codex 记忆整理请求用裸模型名被路由到无权限账号并重试 3 次。

## 落地建议（给"多 harness 统一记忆"的需求）

1. 快速可用：装社区 memory 插件（Respire 或 OpenViking）。挂在 magpie 网关后的
   所有 agent（含 Hermes，若经 127.0.0.1:3425）自动吃到召回/沉淀。
2. 长期可控：自建记忆服务（Mem0 / Hindsight / 自研）+ 自写 magpie hook 插件
   （onRequest 召回注入、onResponse 捕获落库），同时让 Hermes 通过 MCP 接同一服务；
   捕获侧自行处理"magpie 自请求不走 hook"的缺口。
