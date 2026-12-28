---
name: agent-orchestration-tools
description: Use when user asks about Paseo or agent orchestration tools.
---

# 多编码 Agent 编排工具（agent-orchestration-tools）

调研结论（2026-11-01，来源：GitHub README、HN Show HN、codeagentswarm 横评）。

## 工具格局

同类工具都是"多 agent 并行工作台"的变体：
- **Paseo**（getpaseo/paseo）— 自托管 + 全端覆盖（desktop/mobile/web/CLI），差异化最强
- CodeAgentSwarm — 桌面工作区
- T3 Code — "open-source control plane for coding agents"
- Superset — "code editor for the AI agents era"

## Paseo 要点

- Apache-2.0（README 最新标注；早期为 AGPL-3.0），~15.5k stars（2026-08），单人开发（boudra），无遥测/无跟踪/无强制登录
- 架构：本机 daemon（TypeScript）管理 agent 进程，客户端经 WebSocket 连接；**直接包装第一方 agent CLI 原样运行，不碰 OAuth token**
- Provider：Claude Code / Codex / Copilot / OpenCode / Pi / Antigravity / Muse Code；前置条件 = 至少装好一个 agent CLI
- 核心：并行 agent 各自独立 git worktree；内置编排（agent 可拉起/对话其他 agent）；编辑器/diff/终端/PR/浏览器分屏；手机端是完整原生 App（iOS/Android）
- 语音：本地 Parakeet + Kokoro + Sherpa ONNX，不上云

## 常用命令

```bash
paseo run --provider claude/opus-4.6 "task"       # 启动 agent
paseo ls / attach <id> / send <id> "follow-up"    # 列出/跟随/追加
paseo daemon pair                                  # 生成手机配对二维码（E2EE relay）
paseo --host ssh://user@host ls                    # 经 SSH 管理远程 daemon
```

## 本机状态（fanzuquan 的 Mac）

- /Applications/Paseo.app（自更新；CLI 随 App 发在 `/Applications/Paseo.app/Contents/Resources/bin/paseo`，不在 PATH），本机 daemon 监听 127.0.0.1:6767；桌面端没开时 daemon 通常也停着（`paseo daemon status` → `localDaemon: stopped`）
- 手机配对：App 内 Settings → 主机 → Pair Device（relay 或 Tailscale 直连）；配对到哪个 daemon 就在哪个 daemon 上生成链接
- 配置：~/.paseo/config.json（daemon.listen 等启动项，改后 `paseo daemon restart`；本机 relay.enabled 默认 false）
- 远程主机 1data-a100 已部署 daemon（ssh 别名 `1data-a100`，reese@，0.18.x，新版 CLI 可连），由 Paseo Supervisor 管，systemd 未配、主机重启后需手动 `paseo daemon start`；其 relay 已启用（relay.paseo.sh:443）

## 配对与远程 daemon 状态核查

详表与解码片段见 `references/paseo-pairing-and-hosts.md`。

**判断"本机是否连着远程 daemon"**（无需启动桌面端）：
1. `paseo daemon status`：`localDaemon: stopped` 且 Paseo.app 未运行 → 本机没有任何活动连接。
2. 对比 serverId：`~/.paseo/server-id` 是本地 daemon 的 `srv_…`；桌面端 IndexedDB（`~/Library/Application Support/Paseo/IndexedDB/`）按 `srv_<远程>` 缓存供应商快照。搜到远程 serverId 条目 = 曾连过，时间戳 = 最后连接时间。
3. 本机 daemon 的 remote host 表需要 daemon 在跑：`paseo host ls --json`（停了报 DAEMON_NOT_RUNNING）。要查就 `paseo daemon start` → `paseo host ls --json` → `paseo daemon stop` 恢复原状。
4. 远程 daemon 活着与否：`paseo --host ssh://<ssh别名> daemon status --json` 或 `paseo --host ssh://<ssh别名> ls --json`。

**生成/交付手机配对链接**：
```bash
ssh <ssh别名> 'paseo daemon pair --json'   # 字段：relayEnabled / url / qr(ANSI) / connectionUri
```
- `url` = `https://app.paseo.sh/#offer=<b64url>`，解码 = `{v,serverId,daemonPublicKeyB64,relay:{endpoint,useTls}}`：**静态内容、无 nonce，daemon keypair 不变就一直有效**；`qr` 编码的就是该 url。
- `connectionUri` = `relay://relay.paseo.sh:443/<serverId>?key=<secret>`：含密钥的 CLI `--host` 串，别当成链接发出去。
- 交付偏好：聊天里给**一行可复制的链接**（写 `link.txt` 并 `pbcopy` 放剪贴板）+ 保留 `qr.png`；终端字符画二维码在聊天字体下会被拉伸扫不出，不要作为主交付物。
- 工具输出里长 base64（含完整配对链接）会被运行时脱敏成 `…`；被脱敏片段以 `{{SECRET_…}}` 占位符给出时，在回复/脚本里原样写回会被自动还原。无法还原时把链接写文件（`link.txt`）后读原文或 `pbcopy` 交给用户，别手抄脱敏输出。
- 给手机配对远程 daemon（如 a100）直接 ssh 到远程跑 `pair`；本机 daemon 没跑时本地 `pair` 也是 DAEMON_NOT_RUNNING。

## 远程 daemon 部署与 Import session（2026-11-15 实测）

**Remote SSH 前置**：桌面端 Add host → Remote SSH 报 "Failed to connect … socket" = 远程 6767 没有 daemon。SSH 传输只隧道到已运行的 daemon，不会安装/启动它。远程 Linux 部署：

```bash
npm install -g @getpaseo/cli --registry=https://registry.npmmirror.com --allow-scripts=esbuild,node-pty,msgpackr-extract
paseo daemon start
```

npm 新版默认拦截 install-scripts：node-pty（daemon 的 PTY 核心原生模块）被静默跳过编译，CLI 本体能装上、终端功能运行期才坏。识别：安装输出末尾 `npm warn install-scripts Run npm install -g --allow-scripts=…`；处置：带 `--allow-scripts=<列表>` 重装，装完 `paseo --version` 验证。验证连接：`paseo --host ssh://<别名> daemon status` → `connectedDaemon: reachable`，providers 字段显示远程可用 CLI。daemon 必须与目标用户同身份运行（要访问其 herdr socket、会话存储、项目文件）。

**Import session = 接管同一会话，不是复制**（入口在 New workspace 界面；CLI 为 `paseo import`）。OpenCode 实测机制：Paseo daemon 经 `opencode serve` 驱动同一引擎、写同一个 opencode.db，session ID 与 herdr pane 持有的完全一致（`herdr agent list` 的 `agent_session.value` 比对即可确认）。底层 CLI 的配置、凭据、插件照常生效。

**跨工具同步规则**：Paseo 侧新轮次即时落共享 DB，但 herdr 里的 TUI 启动时把会话载入内存、不实时重读数据库 → Paseo 的对话在 TUI 画面不可见，须退出 TUI 重新 resume 才能看到。双进程共挂同一会话时，一次只在一端驱动，结束当前轮再切换端。

**托管 worktree 存放位置与既有 worktree 接入**（2026-11-24 复核）：
- Paseo 托管 worktree 默认落 `~/.paseo/worktrees/<仓库路径哈希>/<随机slug>/`；根目录可改：`paseo daemon config set worktrees.root <绝对路径>` + `paseo daemon restart`（只影响之后新建的，不搬已有；A100 当前未设置）。
- 已手工建好的 git worktree（如 `/data/worktrees/daxllm/*`）接入 Paseo 用 Local Workspace：`paseo workspace create --isolation local --path <worktree路径> --project <项目id> --title <名>`。不要用默认 isolation=worktree（会重复建 checkout）。worktree 生命周期只由一方（git worktree add）管理，Paseo 只打开。

**局域网 SSH 隧道接入 a100 daemon**（relay 太慢时用，2026-12-23 定案）：relay.paseo.sh 实测慢已弃用。3090_2 机器（=1data-gpu-dev2，10.10.128.240；其 ~/.ssh/config 有 `Host a100-reese` → 36.138.252.230 user reese）上建 ssh 本地转发暴露 0.0.0.0:16767 → a100 127.0.0.1:6767。位置：`herdr --machine 3090_2` misc 工作区 socks 标签页（tab w2:t3）的 w2:pD 空闲 bash（p5=microsocks -p 12140、pC=nvim 均占用）。命令：`while true; do ssh -N -L 0.0.0.0:16767:127.0.0.1:6767 -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -o ServerAliveCountMax=3 a100-reese; sleep 5; done`（必须显式 0.0.0.0，否则只绑 localhost）。LAN 客户端验证：`paseo --host 10.10.128.240:16767 ls`（本机 10.10.126.118 实测列出 a100 28 个 agent）。隧道依赖该 pane/机器存活，重启后需重跑；a100 另开 Tailscale `100.126.40.115:6767` 可直连。

**桥接**：herdr pane 里可直接跑 Paseo CLI（herdr 显示为普通终端、无 agent 状态检测）；Paseo 工作区终端里可跑 `herdr agent attach <pane-id>` 接管 herdr agent 的原生 TUI。

## 安装套路（Electron DMG 类应用通用）

见技能 software-install-guide §二 macOS 本机"DMG 图形应用标准套路"与"Electron 应用的官方校验和"（latest-mac.yml 的 sha512 是 base64 非 hex）。
