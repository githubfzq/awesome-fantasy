# AI Agent 会话迁移到 git worktree：机制与实测结论

调研日期 2026-11-16，本机实测（codex-cli 0.167.0 / opencode 1.19.0 / paseo 0.15.4）。

## 结论速览

| Agent | 是否支持把主工作区对话迁到 worktree 且保留原对话 | 推荐手段 | 会话 ID 是否变化 |
|---|---|---|---|
| Codex | 支持 | app-server `thread/fork` 带 `cwd` 参数；或 `codex fork --worktree`（CLI 自动建托管 worktree）；或直接改 rollout 文件 `session_meta.cwd` | fork 会变（原线程保留）；改元数据不变 |
| OpenCode | 支持 | `POST /experimental/control-plane/move-session`（destination.directory = worktree 路径）| **不变**（同一个 ses_ id）|
| Paseo | 支持（编排层） | `paseo import <thread-id> --provider codex --cwd <worktree>`；OpenCode 同理 `--provider opencode` | 不变 |

关键点：**Codex 的 cwd 元数据在 rollout JSONL 的 `session_meta` 行里，不在 SQLite**；OpenCode 的 cwd 在 `opencode.db` 的 `session.directory` 列。

## Codex 细节

存储位置（CODEX_HOME = ~/.codex）：
- `sessions/YYYY/MM/DD/rollout-<ts>-<thread-uuid>.jsonl` —— 每行一个事件；**第一行是 `session_meta`，其中 `payload.cwd` 与 `payload.runtime_workspace_roots` 就是工作区元信息**。
- `state_5.sqlite` → `threads` 表（有 `cwd` 列，与 rollout 里的 cwd 重复）。
- `thread_history_1.sqlite` → `thread_turns` / `thread_items`（分页历史）。
- `session_index.jsonl` → 线程名索引。

已实测确认的行为：
1. `codex resume <id>`（在任意 cwd 下执行）**不改变** rollout 的 `session_meta.cwd`，但会新增一行 `turn_context`，其 `cwd` 为本次运行目录；`state_5.sqlite.threads.cwd` 会跟着变成新目录。也就是说"续跑"与"元信息"是两件事。
2. app-server `thread/resume` 支持传 `cwd` 参数（schema: `ThreadResumeParams.cwd`），返回体里 `cwd` / `environments[].cwd` 即为目标 worktree；但**不会写回 rollout 的 session_meta**。
3. app-server `thread/fork` 支持 `cwd` 参数 → 新线程 id + `forkedFromId` 指向原线程 + 完整历史（实测 fork 出 25 turns）。CLI 对应 `codex fork --worktree` / `codex exec fork --worktree`：会在 `~/.codex/worktrees/<pid>/<repo>` 下**新建托管 worktree**（不是你已有的 /data/worktrees/...），并把对话 fork 进去。
4. **决定性的实验**：把 rollout 首行的 `session_meta.payload.cwd` 与 `runtime_workspace_roots` 改成 worktree 路径后，`thread/list` 的 `cwd` 过滤器立刻能命中该线程，`thread/read` 返回 `cwd` = worktree 且 turns 完整（25 turns 全部保留）。而只改 `state_5.sqlite.threads.cwd` 是**无效**的——`thread/list` 仍按 rollout 里的旧 cwd 归类。
   → 迁移 Codex 会话工作区元信息 = 改 rollout 首行 session_meta（可选同时改 SQLite 的 threads.cwd 以保持一致）。
5. `thread/list` 只列出**顶层**线程（179 个 subagent 线程不出现），且只列出 cwd 落在已知 project 根下的线程；主工作区 42 个 + idp_studio 1 个 = 43 行即为上限。把 config.toml 里 `[projects."<worktree>"] trust_level = "trusted"` 加上**没有**扩大 list 范围（trust 只影响能否执行命令，不影响列举）。

## OpenCode 细节

存储位置：单个 SQLite `~/.local/share/opencode/opencode.db`
- `session` 表：`id` (ses_xxx)、`project_id`、`directory`（**工作区元信息就是这一列**）、`title`。
- `message` / `part` 表按 `session_id` 外键挂历史。
- `project` / `project_directory` 表：worktree 目录已作为 `strategy='git_worktree'` 挂在同一个 project 下。

官方 API（`opencode serve` 暴露于 `http://127.0.0.1:<port>/`）：
```
POST /experimental/control-plane/move-session
{"sessionID":"ses_xxx","destination":{"directory":"/data/worktrees/daxllm/<name>"},"moveChanges":false}
→ 204 No Content
```
实测：session.directory 就地改成 worktree 路径，130 条 message + 569 条 part 全部保留；随后在该 session 里跑 `pwd`，bash 工具返回的就是 worktree 路径，即**后续 turn 确实在新工作区执行**。

约束：destination 必须属于同一个 project（`project_directory` 表里 git_worktree 策略已登记），否则报 `MoveSessionError: Destination directory belongs to another project`——同一仓库的其它 worktree 是允许的。

替代方案 `opencode export` + `opencode import`：
- export 产出 `{info, messages[]}` JSON，`info.directory` 是原工作区。
- import 时若保持原 `msg_xxx` / `prt_xxx` id，会与库中已有行冲突 → **message 行插不进去（msgs=0）**，只有 part 落库且仍指向旧 message id。
- 正确做法：改 `info.directory` 为 worktree 路径，并给 message/part 生成新 id（`msg_mig...` / `prt_mig...`）并同步改 part 的 `messageID` → 实测 130 msgs + 569 parts 完整导入新 session。
- 但 import 会**新建** session id（不是迁移），且 OpenCode 侧 `move-session` 更直接。

## Paseo 编排层

- `paseo ls` / `paseo inspect` 的 CWD 列来自 Paseo 自己的 agent 记录（`~/.paseo/agents/<路径slug>/<agent-id>.json` 的 `cwd` 与 `workspaceId`），与 provider 内部元信息是两套。
- 官方迁移入口就是 `paseo import`：
  ```
  paseo import <thread-or-session-id> --provider codex --cwd /data/worktrees/daxllm/<name>
  paseo import <ses_id>        --provider opencode --cwd /data/worktrees/daxllm/<name>
  ```
  实测两者都返回 `{"status":"created","cwd":"<worktree>"}`，且 `paseo logs` 能看到**原对话历史**（Codex 三条 User 消息原样出现）。
- 注意：`paseo import` 只改 Paseo 侧记录，**不会**改 provider 的会话元信息。实测 Codex 侧 `state_5.threads.cwd` 仍是原目录（`/tmp/wtx-g`），rollout session_meta 也没动。若要让 Codex/OpenCode 自身也认这个 worktree，需要额外做上面的元信息改写。
- 阻碍：`paseo import` 要求目标 thread 没有活跃 writer（`thread ... already has an active writer`）——先关掉正在跑的 codex TUI/exec 进程。
- 代码依据：`@getpaseo/server` 的 `providers/codex-app-server-agent.js`（`thread/resume` 时把 `params.cwd = this.config.cwd`）与 `providers/opencode/v2/agent.js`（`resumeSession` 用 `overrides?.cwd ?? handle.metadata?.cwd`）。

## 「只改 Paseo 侧记录够不够？」——分 provider，答案不同（2026-11-16 追加实测）

这是最容易误判的一点：**`paseo import --cwd <worktree>` 对 OpenCode 不够，对 Codex 够。**

### OpenCode：不够，必须先 move-session

实测（session 原本 directory = 主工作区）：

| 步骤 | 后续 turn 里 bash `pwd` 的结果 |
|---|---|
| 只 `paseo import --cwd /data/worktrees/daxllm/m30-headroom` | `/home/reese/projects/idp2-llm-finetune` ← **仍在主工作区** |
| 先 `move-session` 到 worktree，再 `paseo import --cwd <worktree>` | `/data/worktrees/daxllm/m30-headroom` ✅ |

原因：OpenCode 的 opencode provider 在 `resumeSession` 里用的是 `handle.metadata?.cwd` / `overrides.cwd`，但**会话自身的 `session.directory` 决定工具实际在哪执行**。Paseo 传过去的 cwd 只影响 Paseo 侧记录和 provider 的连接参数，改不了 `session.directory`。所以 OpenCode 必须：
```
POST /experimental/control-plane/move-session {"sessionID":"ses_x","destination":{"directory":"<worktree>"}}
paseo import ses_x --provider opencode --cwd <worktree>
```
两步顺序不能反（move 后再 import；先 import 再 move 也能生效，但 Paseo 侧的 cwd 需一致）。

### Codex：够（运行时层面）

`paseo import --cwd <worktree>` 后，实测该 thread 的 rollout 追加了 `turn_context`，其 `cwd` = worktree（4 次 turn_context 全部是 worktree），且 `state_5.threads.cwd` 也变成 worktree —— 即 Codex 侧**运行时**工作区已经是 worktree。

Codex 的 app-server `thread/resume` 接受 `cwd` 参数，Paseo 的 codex provider 在 resume 时传 `params.cwd = this.config.cwd`（`codex-app-server-agent.js`），所以运行时 cwd 直接生效。

**运行时 cwd = `turn_context.cwd`（已用历史 rollout 确定性证明）**：
- 扫描本机 232 个 rollout：`exec_command` 不带 `workdir` 的调用，`pwd` 输出恒等于该 turn 的 `turn_context.cwd`（3/3 一致，0 反例）。
- 带 `workdir` 的调用 1162 次中，1141 次与 `turn_context.cwd` 不同（模型自己选的目录，例如指向某个 worktree）——即 Codex 允许模型逐次覆盖工作目录，默认目录才是 turn_context.cwd。
- 所以：`paseo import --cwd` 改的是**默认工作目录**；模型仍可用 `workdir` 指向别处。

### 两层区分（Codex / OpenCode 通用）

- **运行时工作区**（工具默认在哪跑）：Codex 由 `paseo import --cwd` 传的 resume cwd 决定（写进 `turn_context.cwd`）；OpenCode 由 `session.directory` 决定。
- **元信息归属**（`thread/list` / `session.list` 归到哪个工作区）：Codex 看 rollout 首行 `session_meta.cwd`（`paseo import` 不改它）；OpenCode 看 `session.directory`（move-session 改了它）。

即：Codex 侧 `paseo import` 后，**运行时**已在 worktree，但 `thread/list` 仍按 rollout 首行把线程列在旧 cwd 下（只改 `state_5.sqlite` 无效——cx9 对照实验：只改 DB 行时仍列在旧 cwd；改 rollout 首行后才列到新 cwd，且 `thread/read` 返回新 cwd、25 turns 完整）。OpenCode 侧 move-session 一步同时解决归属与执行位置。

## macOS Paseo APP 图形界面：如何等效 `paseo import --cwd`（2026-11-16 逆向 + 实测）

APP 与 CLI 共用同一个 daemon RPC `import_agent_request`（`{providerId|provider, providerHandleId|sessionId, cwd, workspaceId?}`），
所以 GUI 能做与 CLI 同等的事——**但 GUI 只能"选一个已有的工作区"，不能自由输入任意 cwd**。这是与 CLI `--cwd` 的本质差别。

### 三个入口（都打开同一个 ImportSessionSheet）

| 位置 | testID | cwd / workspaceId 来源 |
|---|---|---|
| 工作区顶栏「...」菜单 → Import session | `workspace-header-import-agent` | 当前工作区的 cwd + workspaceId |
| 新建工作区页的 Import 按钮 | `new-workspace-import-session` | 只有 serverId，**无 cwd / 无 workspaceId** |
| Open project 首屏的 Import session 卡片 | `open-project-import-session` | 只有 serverId，**无 cwd / 无 workspaceId** |

### GUI 的两条核心逻辑（读 web bundle 得到）

1. **列表作用域**：`ce = te ? null : E ?? null`。`te` 是 "Show all" 开关。
   - 未点 Show all → `ce = 当前工作区 cwd` → 列表**只含 cwd 等于该工作区**的会话（服务端 `listImportableProviderSessions` 用 `createRealpathAwarePathMatcher(request.cwd)` 过滤）。
   - 点了 Show all → `ce = null` → 变成**全机列表**（不按 cwd 过滤）。
2. **导入时发什么**：固定 `cwd: t.cwd`（**条目自己的 cwd**，不是用户输入的路径），workspaceId 由 `resolveImportTarget` 决定：
   ```
   resolveImportTarget({entryCwd, workspaceCwd, workspaceId, isScopedListing}) =
     !workspaceId || !workspaceCwd            -> { crossWorkspace: true }              // 不发 workspaceId
     isScopedListing || entryCwd===workspaceCwd -> { workspaceId, crossWorkspace: false }
     否则                                      -> { crossWorkspace: true }
   ```
   `isScopedListing` = `ce !== null`（即没点 Show all）。

### 服务端的硬约束（实测确认）

- `cwd` 与 `workspaceId` 不匹配 → 直接报错 `Import cwd does not match workspace: <id>`（实测复现）。
- 只给 `cwd` 不给 `workspaceId` → 服务端按 cwd 找/建工作区（**这正是 CLI `--cwd` 的语义**）。
- 同一 provider session 只能导入一次，重复导入报 `Provider session is already imported`。
- Codex 目标 thread 有活跃 writer 时报 `thread ... already has an active writer`。

### 实测矩阵（opencode provider，主工作区会话 → worktree 工作区）

| # | 发送内容 | 结果 |
|---|---|---|
| A | `cwd=主工作区`，无 workspaceId | OK，agent 落在主工作区 `wks_de3118342e41de0e` |
| B | `cwd=worktree`，无 workspaceId | OK，agent 落在 worktree `wks_5271c12746cfc7bb` |
| C | `cwd=worktree` + worktree 的 workspaceId | OK，同上 |
| D | `cwd=主工作区` + worktree 的 workspaceId | **ERROR** `Import cwd does not match workspace` |
| E | `cwd=主工作区` + 主工作区 workspaceId | OK，落在主工作区 |

B 与 C 成功说明：**`cwd` 单独就能把 agent 放到 worktree**；D 失败说明 GUI 绝不能把"主工作区 cwd"和"worktree workspaceId"配对发出。

### GUI 的实际限制（关键）

GUI 发出的 `cwd` **恒等于条目自己的 cwd**，没有输入框让你改成别的路径。所以：

- 想在 APP 里把主工作区的会话导到 worktree 工作区，**APP 本身做不到**——GUI 只能把会话导入到它自己所属的工作区。
- 可行的 GUI 路径是**先改 provider 侧归属元信息，再在 APP 里导入**：
  - OpenCode：先 `move-session` 把 `session.directory` 改成 worktree → 该会话就会出现在 worktree 工作区的"Import session"列表里（scoped 列表按 cwd 过滤），点它导入即可。
  - Codex：先改 rollout 首行 `session_meta.payload.cwd` + `runtime_workspace_roots` 为 worktree → 同理，该线程会出现在 worktree 工作区列表里。
  - 导入后 APP 里 agent 就挂在 worktree 工作区下。
- 反过来：**"Show all" 全机列表里选中一个别的目录的会话并导入 → 它会落到自己 cwd 对应的工作区**（crossWorkspace 分支只发 cwd 不发 workspaceId，服务端按 cwd 找/建工作区），不会落到你当前正看着的工作区。
- 新建工作区页 / Open project 首屏的导入没有 cwd/workspaceId → 等价于 CLI 不带 `--cwd`，按会话自身 cwd 归位。

### 等效操作速查

| 目标 | CLI | macOS APP |
|---|---|---|
| 会话→worktree 工作区 | `paseo import <id> --provider codex --cwd <worktree>` | 先改 provider 元信息，再在 worktree 工作区点 Import session |
| 只看本工作区会话 | `paseo import` 后看 `paseo ls` | 默认就是 scoped（不点 Show all） |
| 看全机会话 | — | 点 "Show all"（`importSession.actions.showAll`） |

## Codex 托管 worktree（`/worktree`、`--worktree`）与默认目录（2026-11-16 实测 + 上游源码核对）

### `/worktree` 是什么

Codex 0.169.0 的 TUI 斜杠命令。作用：在**独立的 git worktree（detached HEAD）**里开一条新会话，或把当前会话切到已有 worktree。

- 二进制里明确的文案：*"When worktree support is available, use **/worktree** to start or continue a conversation in a separate Git worktree."*
- TUI 里点开是三选项浮层：`Use current Git worktree` / `Create new Git worktree`（说明 "Create a separate checkout of this repository in another directory"）/ 以及是否 `Continue current conversation`（保留历史）或 `Start new conversation`。
- 等价的非交互入口：`codex --worktree`、`codex exec --worktree`、`codex fork --worktree <ID>`、`codex exec fork --worktree <ID>`。
- 模型侧还有动态工具 `create_worktree` / `list_worktrees` / `get_worktree_creation_status`。

### 目录布局（实测 + 上游 `codex-rs/worktree/src/paths.rs`）

```
<root>/<4位十六进制桶>/<仓库目录名>/
```
- 桶名 = **随机 UUID v4 的前 4 位十六进制**（源码 `Uuid::new_v4().simple()` 取 `identifier[..4]`），不是仓库路径哈希、不是 PID、不是分支名。同一仓库每次新建都会换一个桶（实测 6204/cc45/315a/38c9/43dd/573e/af72/c45d/d2b7…）。
- 内层目录名 = 仓库根的目录名（`source_root.file_name()`）。
- worktree 是 **detached HEAD**（`git worktree add --detach --no-checkout <root> <sha>`），不是分支。
- 默认 root = `$CODEX_HOME/worktrees`（即 `~/.codex/worktrees`）。

### 唯一的配置入口：`[desktop] git-worktree-root`

```toml
# ~/.codex/config.toml
[desktop]
git-worktree-root = "/home/reese/projects/idp2-llm-finetune/.worktrees"
```
配套键（同在 `[desktop]` 下）：
- `worktree-auto-cleanup-enabled`（bool，默认 true；**CLI 路径强制为 false**，仅 Desktop 生效）
- `worktree-keep-count`（正整数，默认 15；CLI 不做自动清理）

上游 `codex-rs/worktree/src/settings.rs` 的校验规则：
- 必须是字符串；**必须是绝对路径**（相对路径直接 `bail!("desktop.git-worktree-root must be an absolute path")`）
- 空字符串 = 回落到 `$CODEX_HOME/worktrees`
- 相对 `~` **不展开**，必须写全绝对路径

### 关键限制：只认全局配置，项目级配置无效（实测确证）

上游 `codex-rs/exec/src/lib.rs` 有明确注释：

> `// Allocation belongs to the host, not this session's project, profile, or overrides.`

CLI 侧调用是：
```rust
let host_config = load_bootstrap_config_or_exit(&codex_home, /*cwd*/ None, Vec::new(), LoaderOverrides::default(), ...).await;
let settings = WorktreeSettings::for_cli(&codex_home, host_config.config_toml.desktop.as_ref())?;
```
即：**cwd 传 None（不读项目配置）、CLI overrides 传空 Vec（`-c` 不生效）、LoaderOverrides::default()（只读全局 `~/.codex/config.toml`）**。

实测（codex 0.169.0，`codex --no-daemon exec fork --worktree`）：
| 配置位置 | 结果 |
|---|---|
| 全局 `~/.codex/config.toml` 的 `[desktop] git-worktree-root` | **生效** → worktree 落在 `/tmp/global-root-test/4fa8/wtproj` |
| 项目级 `<repo>/.codex/config.toml` 的同名键 | **无效** → 仍落在默认 `~/.codex/worktrees/<桶>/` |
| `-c 'desktop.git-worktree-root="..."'` 命令行覆盖 | **无效** → 仍落在默认根 |

补充：项目级 `.codex/config.toml` 本身**会被读取**（把 TOML 写坏会让 `codex doctor` 报 `config could not be loaded`；`[features]` 覆盖也会生效），只是 `[desktop].git-worktree-root` 这一项被 worktree 分配路径特意排除在项目层之外。

### 结论：想要 `<项目>/.worktrees/<worktree名>` 这个布局

Codex 原生**做不到**，原因是两层的目录名都不由你定：
1. 桶名是随机 4 位十六进制；
2. 内层名是**仓库目录名**，不是 worktree/分支名。

能做到的最接近形态：
```toml
[desktop]
git-worktree-root = "/home/reese/projects/idp2-llm-finetune/.worktrees"
```
→ 实际得到 `/home/reese/projects/idp2-llm-finetune/.worktrees/<4位随机十六进制>/idp2-llm-finetune/`

而且这是**全局**设置，会对所有仓库生效（不是按仓库区分）。本机已有 `/data/worktrees/daxllm/...` 这套自有约定，与 Codex 托管 worktree 是两套并存。

想要「有名字的 worktree 放在项目 `.worktrees/` 下」，实际可行的做法是**不用 Codex 托管 worktree**，自己 `git worktree add .worktrees/<name> <branch>`，再用 `codex -C <path>` / `codex resume` 指过去；Codex 只在 `--worktree` 这条路径上强制使用自己的分配器。


## 半自动方案：手动 `git worktree add` + `codex -C`（2026-11-17 实测，推荐）

**这是绕过 Codex 托管 worktree 分配器、拿到「有名字的 worktree 放在项目 `.worktrees/` 下」的可行路径。**

核心依据：`codex -C, --cd <DIR>` 与 `--worktree` **完全正交** —— `-C` 只指定 agent 的工作根，不触发托管分配器。

```bash
# 1. 手动建命名 worktree：路径、名字、分支全由你定
cd ~/projects/idp2-llm-finetune
git worktree add .worktrees/<name> <branch>

# 2. 三种进入方式
codex -C .worktrees/<name>                      # 新会话（交互式 TUI）
codex -C .worktrees/<name> resume <id>          # 续跑同一线程（线程 id 不变）
codex -C .worktrees/<name> exec fork <id> "…"   # 保留历史地分叉（headless）
```

### 实测结果（codex 0.169.0，scratch repo）

| 场景 | 结果 |
|---|---|
| `codex -C <wt> exec "…"` | `workdir:` 指向 worktree；**rollout 首行 `session_meta.cwd` 也指向 worktree** |
| `codex -C <wt> exec fork <id> "…"` | 新线程 `session_meta.cwd` = worktree；`thread/read` 显示 **2 个 turn**（原回合 + 新回合），**历史完整保留** |
| `codex -C <wt> exec resume <id> "…"` | 同一线程续跑；`turn_context.cwd` = worktree，`db threads.cwd` 也更新，但 **`session_meta.cwd` 仍是原目录** |

关键结论：

1. **新会话与 fork 的 `session_meta.cwd` 就是 worktree 路径** → `thread/list` 会把它归到该 worktree 下。这补上了上面「运行时归属 ≠ 元信息归属」的缺口。
2. **`resume -C` 只改当次 turn 的 `turn_context.cwd`**（rollout 首行 `session_meta.cwd` 与 `runtime_workspace_roots` 不变）→ 线程 id 保留，但归属留在原处。
   - 想让归属也迁到 worktree → 用 `fork`（新线程，cwd 干净）
   - 想保留同一线程 id 继续跑 → 用 `resume`（归属不变，但工具在该 worktree 里执行）
3. **worktree 是绑定分支的正常 worktree**（`git worktree add <path> <branch>`，非 detached HEAD），`git worktree list` 正常可见 —— 与托管 worktree 的 detached HEAD 不同。

### 信任是继承的

三组对照实测（scratch repo，worktree 在仓库内 `.worktrees/wt`）：

| 配置 | 实际 sandbox |
|---|---|
| 无 trust 条目 | `read-only` |
| 只信任**父仓库**路径 | `workspace-write` ✅ |
| 额外信任 worktree 路径 | `workspace-write` |

即：父仓库的 `[projects."<repo>"] trust_level = "trusted"` **已覆盖**其下所有 worktree，无需为每个 worktree 单配信任。

### 与官方 `--worktree` 的取舍

| | 官方 `--worktree` | 半自动 `git worktree add` + `-C` |
|---|---|---|
| 路径/名字 | 随机 4 位桶 + 仓库名 | **完全可控** |
| 分支 | detached HEAD | 绑定指定分支 |
| 配置来源 | 仅全局 `~/.codex/config.toml` | 不需要配置 |
| 影响范围 | 全局 | 仅当前仓库 |
| 出现在「Managed worktrees」浏览器 | 是 | 否（那只是托管池功能） |
| 需要手动步骤 | 无 | 一次 `git worktree add` |

注意 `.worktrees/` 需在 `.gitignore` 中（本仓库第 57 行已忽略）。本机另有 `/data/worktrees/daxllm/...` 约定（7T 外接盘，不占根盘），`codex -C /data/worktrees/daxllm/<name>` 同样可用，两者可并存。

### 坑：headless 场景要用 `codex exec fork`，不是 `codex fork`

`codex fork <id>` 是**交互式 session 选择器**，需要 TTY；无终端时直接报 `Error: stdin is not a terminal`。
脚本/CI 里用 headless 形式：`codex exec fork <id> "prompt"`（同样支持 `-C`）。


## 坑

1. Codex 的 `thread/list` 不列 subagent 线程，也不列不在已知 project 根下的线程 → 光改 cwd 想让 thread「出现在列表里」不够稳，改 rollout 首行最直接。
1a. **GUI 导入的 cwd 恒为会话自身 cwd**：APP 里没有"把会话导入到另一个工作区"的操作；想跨工作区必须先改 provider 侧归属元信息。
2. Codex 「resume 时把 cwd 指向别处」只影响当次 turn（turn_context.cwd），不会迁移元信息；很多脚本误以为 resume 就等于迁移。
2a. **`codex delete --force` / `codex archive` 报 `failed to delete session` 的真实机制**（2026-11-17 用 app-server `thread/delete` RPC 取到确切错误）：
   ```
   thread-store internal error: failed to read session metadata <rollout path>
   ```
   即 **delete/archive 必须先能读出该 thread 的 rollout 会话元数据**；载荷文件缺失或内容不是合法 session_meta 时，两条路径都直接失败（CLI 把底层错误统一压成 `failed to delete session`，`codex archive` 同样失败）。
   可靠处理顺序：
   1. 载荷还在 → 直接 `codex delete --force`；
   2. 载荷已不在 → 重建一个最小合法载荷（首行 `session_meta`，含 `id`/`timestamp`/`cwd`）到 DB 记录的 `rollout_path`，再 `codex delete --force`；
   3. 删完再删掉重建的载荷文件。
   （上游另有 stale-row 现象 openai/codex#36558：delete 移除载荷却留下 DB 行，导致后续每次 delete 都报错。）
2b. 读某个 thread 的用户回合要扫 `response_item/message`（role=user），**不是** `event_msg/user_message`——后者在 exec 来源的 rollout 里不出现，用错类型会误判「历史丢失」。用 app-server 的 `thread/read`（`includeTurns: true`）最可靠。
3. OpenCode `import` 不换 id 就插不进 message 行（静默变 0 条），必须重映射 id。
4. OpenCode 的 `move-session` 是 experimental API，只能通过 HTTP server 调用，CLI 没有对应子命令（`opencode session` 只有 list/delete）。
5. OpenCode 迁移后如果会话记录的 model 在 provider 侧已不存在（如 `opencode/x-preview-f-free`），后续 turn 会报 Model not found——与迁移无关，但会掩盖问题。
6. Paseo 侧 codex provider 走 `thread/resume`（复用原 thread），OpenCode provider 走 `session.get` + resume；两者都不改 provider 的持久化元信息。
