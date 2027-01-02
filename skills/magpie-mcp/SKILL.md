---
name: magpie-mcp
description: Magpie 网关的 MCP 功能（Library/MCP Router/hub）使用与排障。
version: 1.0.0
---

# Magpie MCP

Magpie（/Applications/magpie.app，网关 127.0.0.1:3425，官网 usemagpie.ai）内置 MCP 管理，CLI 是 `/Applications/magpie.app/Contents/MacOS/magpie`。

Library 页的其他标签（RTK、Hooks、子代理、指令/技能分发、billion-context）见技能 `magpie-library`；本技能只讲 MCP 相关。

## 机制

- **Library → MCP**：集中登记 MCP 服务器，`magpie library sync` 写入各 agent 自己的配置（每 server 一条目）。
- **MCP Router（hub，默认关）**：开启后每个 agent 只拿到一个名为 `magpie` 的条目，指向网关 `http://127.0.0.1:3425/mcp/magpie/hub`，由 magpie 统一转发；stdio 类 server 由 magpie 启动并复用（闲置 10 分钟回收）。hub 开着时 GET 返回 405、POST initialize 正常；关着时 initialize 会返回 instructions 说明 hub is off——用这个判断开关状态。
- **Tools on demand（默认开）**：>10 个工具时 agent 只拿到 `find_tools` + `call_tool` 两个工具；要全量列工具可在 Library 关掉，或 URL 加 `?tools=on-demand`。
- **远程访问**：局域网/其他机器连 hub 须 gateway key；**无 model/account/spend 限制的 key 才能拿到本机 stdio 类 server**。magpie 自有 server（web search、图像识别、image、browser、memory）任何 key 都可用（受 key 限制约束）。
- 安全注意：hub 开着时，本机 stdio server 以你的身份运行；无限制 gateway key 等于完全代理，只发给信任的设备。

## 常用命令

```bash
magpie library                     # 看 library 现状（servers、目标 agent、router 状态线索）
magpie library mcp add <name> <url|command args…> [agents=a,b…] [header=K=V…] [env=K=V…]
magpie library mcp show <name>     # JSON 详情（header 会显示 {{SECRET_xxx}} 占位符）
magpie library mcp agents <name> <a,b…|none>
magpie library mcp router on|off
magpie library sync                # 改动后重新写入各 agent
magpie library native copy <server> [agent]  # 从 Codex/Claude Code 自带配置收编
```

## 本机现状（2026-12-26 调研）

- Library 已有：context7（mcp.context7.com，带 auth header，目标 opencode/opencode@wsl）、tavily-serch（npx，→ claude@wsl）、web-reader / web-search-prime / zread（open.bigmodel.cn，→ opencode/workbuddy）、teleagent（magpie 自有，local 不同步）。
- Router/hub 当时是**关**的。
- Hermes 在 `magpie ls` 中被检测到，但不是 library 同步目标；给 Hermes 用要么把 hermes 加进 server 的 agents 再 sync（写入 ~/.hermes/config.yaml 的 mcp_servers），要么 router 开启后 `hermes mcp add magpie --url http://127.0.0.1:3425/mcp/magpie/hub`。
- 改动后须重启 agent 才生效（Hermes MCP 无热加载）。

## 路线 A 实施记录（2026-12-28，已验证）

context7 已分配给 hermes 并 sync 进 ~/.hermes/config.yaml（mcp_servers.context7，url + Authorization）。直连 mcp.context7.com 无需代理，HTTP transport 在 Hermes 主进程内直连、不受 stdio 环境过滤影响。实测 initialize + tools/list 通过：Context7 v4.9.20，工具 resolve-library-id / query-docs。重启 Hermes 后工具名为 mcp_context7_resolve_library_id / mcp_context7_query-docs。改动前备份：~/.config/magpie/backups/2026-12-28_09-36-15.628。

## 每机各自的 magpie（多机环境）

每台机器有自己的 magpie 程序和自己的 `~/.config/magpie/library.json`：**Library 不跨机同步，远程 agent 连你 Mac 的网关只会拿到模型**（MCP/技能/指令/RTK 都不会跟着过去）。多机部署时每台机各自登记自己的 MCP server 并 sync 进本机各 agent；跨机只共享模型层（要么各机把同一台 magpie 配成 Remote magpie provider，要么用 magpie 自己的加密同步 library=yes）。

排查提示：`magpie library` 输出里的 “in your agents, not in the library: <name> (<agent>)” 一行是**某个 agent 里已有、但 library 没登记**的 server——它不会被 sync 带走，也不会被 library 管理。

## 验证连通性的快捷方法

写临时脚本（勿用 shell 单引号塞 python -c，转义会坏）：从 config.yaml 抠出 url+Authorization，POST initialize/tools/list，Accept 头须含 text/event-stream（响应可能是 SSE，取 data: 行），见 ~/.hermes/cache/scratch/probe_context7.py（24h 后会被清）。

## 文档

- https://usemagpie.ai/docs/mcp-router（router、on-demand、远程限制）
- https://usemagpie.ai/docs/remote（gateway key 与远程）
