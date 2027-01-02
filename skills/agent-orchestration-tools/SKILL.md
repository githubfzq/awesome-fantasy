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

## 从 Herdr 多标签页导入到 Paseo 分区

0. **不要为导入一律新建 git worktree**：导入前先查仓库已有 worktree（`git worktree list`，本机约定在 `/data/worktrees/daxllm/<分支名>`），能复用已有 worktree 就不要新建；确无合适的再 `git worktree add`。用户 2026-12-09 明确要求「先复用已有 worktree 再建分区」。
1. 先用 `herdr workspace list`、`herdr tab list --workspace <id>`、`herdr agent list` 和 `herdr pane list --workspace <id>` 建立 tab → pane → provider session ID → cwd 的清单。**`herdr pane list` 没有 `--tab` 过滤选项**（传 `--tab` 报 unknown option），拉全量后按 JSON 里的 `tab_id` 过滤目标 tab 的 pane。一个 tab 可能有多个 Agent；逐项按 pane/session ID 映射，不要按标签名猜，也不要把 pane ID 当作原生会话 ID。`agent` 为空或无 `agent_session` 的 pane 是普通 shell，没有可导入的会话，直接跳过。**分屏左右用坐标判断**：`herdr pane layout --pane <pane-id>`（注意带 `--pane`）返回各 pane 的 `rect`，`x` 更小者靠左；用户说"左侧/右侧会话"时按此定位，不要按 pane 编号或列表顺序猜。
2. 读取 `paseo project ls --json` 与 `paseo workspace ls --json`，确定目标项目 ID、已有 cwd 分区及命名。每个真实 worktree 路径先创建一个 Paseo workspace：`paseo workspace create --isolation local --path <cwd> --project <project-id> --title <tab>`。同一 tab 的多个会话若 cwd 相同，共用一个分区。
3. 确认目标 workspace 已归在预期项目下，再首次导入：`paseo import <provider-session-id> --provider opencode --cwd <cwd> --label herdr_tab=<tab> --json`。CLI 的 import 不提供 `workspaceId` 参数；缺少匹配 workspace 时，daemon 可能按 worktree 单独登记 project/workspace。导入后检查 Agent 持久化记录的 `workspaceId` 确实指向目标分区，不要只凭相同 cwd 或 projectKey 推断归属。**分区按会话 cwd 选，不按 tab 名选**：tab 名叫某方向（如 ner），但其会话很可能运行在主 checkout，此时应落到主仓分区（如 master），而不是同名的 worktree 分区；同名 worktree 分区若被无关旧会话占用，不受影响。
4. 导入后用 `paseo agent update <agent-id> --name <tab-or-task-name> --label herdr_tab=<tab> --json` 整理显示名和来源标签；多会话 tab 用可区分的名称；OpenCode 默认标题形如 `New session - <ISO 时间戳>`，无语义，不要沿用，名称从 tab 线名与会话内容推导。命名惯例：worktree 会话直接用线名（如 `delay`），主 checkout 会话加「· 主仓」后缀（如 `ner · 主仓`），与所在分区对应；同一 tab 内第二个主仓会话再加方位后缀（如 `ner · 主仓（右）`）区分。以 `paseo workspace ls --json`、`paseo ls --all --global --json` 和每个 Agent 的 `paseo logs <agent-id> --tail 2 --json` 验收。确认工作区路径、项目归属、Agent 数量和原有历史内容；只看到 Agent 创建成功不等于历史已经可读。
5. 通过 `git -C <cwd> rev-parse --show-toplevel` 核实每个 cwd。若 Herdr 报告的 cwd 可疑或不是 Git 根目录，读取 provider 持久化元信息；OpenCode 的 `session.directory` 是归属和运行目录依据，可用只读 SQLite 查询核对。禁止根据 pane 的 foreground cwd 擅自改会话目录。**本机没有 sqlite3 CLI**，读 opencode.db 用 `python3 - <<'EOF' import sqlite3 ...` 只读连接（`~/.local/share/opencode/opencode.db`），不要为了查询去装 sqlite3 或卡在这步。

- **先建分区，再首次 import**：没有匹配 workspace 时，Paseo 可能按目录自动登记另一个 project/workspace；之后再创建目标项目的分区会留下同路径重复项。
- **方向换 worktree 时按「归档 → 新建 → 重导」重指分区**：某方向从旧 worktree 迁到新 worktree（分区 title 不变、路径变）时，`paseo workspace archive <旧分区id> --json` 连同其名下 Agent 一起归档——这是退役整个分区的正规途径，不要 delete；归档后先从 `paseo workspace ls --json` 确认旧分区已消失，再 `paseo workspace create --isolation local --path <新worktree> --project <主项目id> --title <线名> --json` 建同名新分区，避免同名双分区并存；最后只重导 cwd 在新 worktree 的会话，cwd 仍在主 checkout 的会话归 master 分区，不随同名分区走。
- **导入前查重**：`grep -rl <session-id> ~/.paseo/agents/` 无命中才导入；同一 Herdr 会话被导入两次会在 Paseo 里留下两个 Agent 记录。命中时不要重复 import，改走刷新：`paseo agent reload <agent-id> --json`（返回 `status: reloaded` 与 `timelineSize`），再用 `paseo logs <agent-id> --tail 2 --json` 的最新消息对照 OpenCode 库（`SELECT max(time_created) FROM message WHERE session_id=...`）确认同步到位。
- **按原生 session ID 导入并逐个核对**：一个 Herdr tab 可同时有多个 OpenCode 会话；共享 cwd 时应导入到同一个 tab 分区，并用独立 Agent 名称区分。
- **不把 Herdr 合成的会话引用当 provider session ID**：若 `herdr agent list` 没有真实 `agent_session`，不要直接把 pane ID 或 Herdr 内部引用交给 Paseo import；先查 provider 是否暴露可恢复的原生会话 ID。
- **保留原 Herdr TUI 时单端操作**：Paseo 导入后可能与 Herdr TUI 共享底层会话数据库，但两边界面不会互相刷新；切换控制端前先读完另一端轮次，同一时刻只在一端发送消息。
- **验证日志别用大 tail**：`paseo logs <agent-id> --tail N --json` 每个 item 带完整 tool 输出，N=200 会吐出 ~25 万字符；验收只取 `--tail 2`，并拿最后一条 messageId/time 对照 OpenCode 库的 `max(time_created)`。
- **会话 cwd 已是目标 worktree 时不要 move-session**：OpenCode 的 `session.directory` 就等于要导入的 worktree 时直接 `paseo import --provider opencode --cwd <worktree>`，不要改动 session.directory，也不动工作区里未提交改动；旧 worktree 上的暂存改动原样保留。
- Paseo 对已有 worktree 的 workspace 可能显示 `isolation=worktree`，即使创建时指定 `--isolation local`。检查 `cwd` 与 `git worktree list --porcelain`，确认仍指向原 worktree，且没有新建重复 checkout。

## 刷新已导入的 Herdr 会话

1. 用 `paseo ls --all --global --json` 按 `labels.herdr_tab`、显示名和 cwd 定位 Agent；用户说“已导入的这个会话”时沿用上次的 Agent ID，不要重新 import。
2. 执行 `paseo agent reload <agent-id> --json`，确认返回 `status: reloaded` 与新的 `timelineSize`。刷新只同步已有 Agent 的时间线，不创建副本，也不改变其分区、名称或 provider 配置。
3. 执行 `paseo logs <agent-id> --tail 2 --json`，核对最新助手消息确实是 Herdr 端刚新增的内容；只看到 `timelineSize` 增大不足以证明预期轮次已同步。汇报时给出 Agent 名/短 ID、时间线规模和最新内容摘要，并提醒后续可重复同一刷新命令。

## 会话迁移到 git worktree

以下规则始终适用（机制已核对上游源码 + 本机实测）：

1. **元信息在 provider 侧，不在编排层**。`paseo import` 只改 `~/.paseo/agents/` 下的记录与 provider 的连接参数；provider 自己的会话归属元信息必须单独改：Codex = rollout JSONL 首行 `session_meta.payload.cwd`（**不在 SQLite**，改 `state_5.sqlite` 的 `threads.cwd` 无效）；OpenCode = `opencode.db` 的 `session.directory` 列。
2. **两层必须分开看**：运行时工作区（工具实际在哪跑）≠ 元信息归属（列表归到哪个工作区）。Codex 运行时由该 turn 的 `turn_context.cwd` 决定（模型仍可用单次 `workdir` 覆盖）、归属看 rollout 首行；OpenCode 两者都由 `session.directory` 决定。
3. **OpenCode 必须先 move-session 再 import**：只 `paseo import` 不改 `session.directory`，工具仍跑在原目录。`move-session` 是 experimental HTTP API（无 CLI 子命令），session id 不变；destination 必须同 project，否则报 `Destination directory belongs to another project`。
4. **Codex 要"有名字的 worktree"就别用 `--worktree`**：托管分配器固定产出 `<root>/<4位随机十六进制桶>/<仓库目录名>/`（桶名 = UUID v4 前 4 位，不是路径哈希/PID/分支名），且根目录只能靠全局 `~/.codex/config.toml` 的 `[desktop] git-worktree-root` 改——**项目级 `.codex/config.toml` 与 `-c` 覆盖都无效**（上游注释："Allocation belongs to the host, not this session's project, profile, or overrides"）。改成 `git worktree add <path> <branch>` + `codex -C <path>` 即可完全控制路径/名字/分支。
5. **`codex -C` 与 `--worktree` 正交**：`codex -C <wt> exec` 建的新会话，其 rollout 首行 `session_meta.cwd` 就是 worktree 路径（列表归属随之正确）；`codex -C <wt> exec fork <id>` 保留完整历史（用 `thread/read` 核验）；`codex -C <wt> resume <id>` 线程 id 不变但只改 `turn_context.cwd`、归属留在原处。
6. **父仓库的 trust 覆盖其下所有 worktree**，包括仓库路径之外的 worktree —— 不必逐个 worktree 配信任。
7. **APP 界面无法跨工作区导入**：GUI 发出的 `cwd` 恒等于会话自身 cwd，只能"选已有工作区"、不能输入任意路径。跨工作区必须先做第 1/3 条的元信息改动。`cwd` 与 `workspaceId` 不匹配会被服务端拒绝（`Import cwd does not match workspace`）。
8. **headless 用 `codex exec fork`**：`codex fork` 是交互式选择器，需要 TTY，无终端报 `stdin is not a terminal`。

### 决策表：把已有会话搬进 worktree

| 目标 | 手段 | 会话 id |
|---|---|---|
| Codex：运行时进 worktree | `paseo import <id> --provider codex --cwd <wt>` | 不变 |
| Codex：归属也进 worktree | 改 rollout 首行 `session_meta.cwd` + `runtime_workspace_roots` | 不变 |
| Codex：保留历史地进 worktree | `codex -C <wt> exec fork <id> "…"` | 变（新线程） |
| OpenCode：运行时 + 归属一起进 | `move-session` → `paseo import --provider opencode --cwd <wt>` | 不变 |
| 想要路径/名字可控的 worktree | `git worktree add <path> <branch>` + `codex -C <path>` | 视用法 |

深度内容（源码出处、实测矩阵、托管分配器细节、APP 三个入口、踩坑与清理方法）见 references/session-migration-worktree.md。Paseo 项目分区归属与重复工作区修复见 references/paseo-workspace-import.md。

## 常用命令

```bash
paseo run --provider claude/opus-4.6 "task"       # 启动 agent
paseo ls / send <id> "follow-up"                # 列出/追加消息
paseo attach <id>                                # 仅输出流，非交互界面
paseo daemon pair                                  # 生成手机配对二维码（E2EE relay）
paseo --host ssh://user@host ls                    # 经 SSH 管理远程 daemon
```

## Pi 会话恢复与跨模型接替

- `paseo attach` 不是交互界面；要真正的 Pi TUI，用 `pi --session <uuid>` 恢复 `~/.pi/agent/sessions/` 下的底层会话文件。
- 模型额度耗尽时用 ce-handoff 写交接文档 + herdr 新 pane 起新模型接替；同名模型在不同 provider 组是不同额度池，换组即可。

详细流程与命令见 references/pi-agent.md。

## OpenCode subagent 模型排障

- 模型 ID 以 `magpie sync && opencode models magpie` 的实时输出为准，ID 区分大小写；composer 里的显示名不能直接写入配置。
- 全局默认、small model 与显式 subagent 模型都在 `~/.config/opencode/opencode.jsonc`；修改后解析 JSON，并逐一核对引用是否存在于 `provider.magpie.models`，避免只修报错的一个代理。
- 真实委托验证要由 primary agent 通过 `task` 调用 subagent；`opencode run --agent <subagent>` 会拒绝非 primary agent 并回退默认代理，不能验证子代理模型路径。
- 最小验证让子代理只返回 `OK`，同时保留 task 结果中的 `Model routing` 行，以实际 provider/model 证明修复生效。

## 本机状态（Mac 侧历史记录；本 Linux 主机按上段 CLI 方式跑 daemon 即可）

- v0.14.0 arm64 已装 /Applications/Paseo.app（2026-11-01，SHA512 校验通过），daemon 监听 127.0.0.1:6767
- 手机配对：App 内 Settings → 主机 → Pair Device（relay 或 Tailscale 直连）
- headless/远程机器：`npm install -g @getpaseo/cli`
- 配置：~/.paseo/config.json（daemon.listen 等启动项，改后 `paseo daemon restart`）

## 安装套路（Electron DMG 类应用通用）

见技能 software-install-guide §二 macOS 本机"DMG 图形应用标准套路"与"Electron 应用的官方校验和"（latest-mac.yml 的 sha512 是 base64 非 hex）。
