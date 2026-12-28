# Paseo worktree 分区与导入归属

## 首次导入时避免重复项目

Paseo 的 Agent 同时有 `cwd` 和 `workspaceId`。cwd 一样不代表它归属同一个分区；每个 git worktree 也不应自动成为独立项目。

1. 先用 `paseo project ls --json` 取主项目 ID，并用 `paseo workspace ls --json` 检查目标 worktree 是否已有分区。
2. 对尚无分区的 worktree，先创建并明确传入主项目 ID：
   ```bash
   paseo workspace create --isolation local \
     --path <worktree> --project <main-project-id> --title <partition-name> --json
   ```
   已有 worktree 即使返回 `isolation: worktree`，也要核对 `cwd` 与主项目 ID；不要因 isolation 字段就另建 checkout。
3. 再以原生 session ID 导入：
   ```bash
   paseo import <provider-session-id> --provider opencode \
     --cwd <worktree> --label herdr_tab=<tab> --json
   ```
   CLI 没有 workspace ID 参数。导入后读取 `paseo workspace ls --json` 和 Agent 的本地记录，确认 Agent 的 `workspaceId` 指向目标主项目分区。
4. 查看 `paseo logs <agent-id> --tail 2 --json` 确认旧历史可读；用 `paseo inspect <agent-id> --json` 核对路径和状态。

不要在第一次 import 之后才创建目标分区：daemon 可能已按 worktree cwd 自动创建一个独立项目与工作区。重复创建一个同路径的目标 workspace 不会自动把已有 Agent 重新挂过去。

## 已导入到错误项目时的修复

若尚未导入，可从目标 workspace 的导入入口开始，让 GUI 请求携带目标 workspaceId。若 Agent 已导入到错误 workspace，CLI 与 GUI 均没有把既有 Agent 重挂到另一个 workspace 的通用移动操作；`paseo workspace archive` 会处理该 workspace 拥有的 Agent，不要直接 archive 或 delete 以为只是清理空分区。

若必须修复本机 JSON 状态，先确认 daemon 中相关 Agent 均为 idle/closed，并确认没有其他 Agent、workspace 或项目依赖孤立项目。按下列顺序操作：

1. 记录目标 workspace ID、孤立 workspace ID、孤立 project ID、Agent ID 和 provider 原生 session ID；备份 `~/.paseo/projects/workspaces.json`、`~/.paseo/projects/projects.json` 与对应的 `~/.paseo/agents/<cwd-slug>/<agent-id>.json`。
2. 执行 `paseo daemon stop`，确认 `paseo daemon status --json` 显示 stopped，避免 daemon 将内存中的旧关联写回文件。
3. 在 Agent JSON 中只把 `workspaceId` 改为已存在的目标分区 ID。随后从 workspaces JSON 移除孤立 workspace；仅当该孤立 project 已没有任何 workspace 引用时，才从 projects JSON 移除该 project。保留 Agent ID、runtimeInfo/sessionId、persistence 和原 provider session 数据。写临时文件后原子替换，避免半写 JSON。
4. 执行 `paseo daemon start`。用 `paseo project ls --json` 确认没有独立项目，用 `paseo workspace ls --json` 确认 worktree 只在主项目下出现一次；核对 Agent 持久化 `workspaceId`、`paseo inspect` 和 `paseo logs`，确保关联、状态与历史仍在。
5. 任一校验不通过时，先停止 daemon，再从备份恢复全部文件后启动；不要带着部分状态继续操作。

直接改本地状态是缺少服务端迁移命令时的恢复手段。只在能确认 JSON 结构、依赖关系及 daemon 生命周期的本机环境使用；不能把它当成跨主机/远程 Paseo 的通用操作。
