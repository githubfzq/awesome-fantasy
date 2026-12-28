---
name: herdr-cli
description: 操作 herdr 终端的 pane（分屏/发命令/读输出）；herdr tab 非 iTerm2。
agent_created: true
---

# herdr CLI pane 操作（herdr-cli）

herdr（/opt/homebrew/bin/herdr）是独立的终端 workspace 管理器，有自己的 server（socket `~/.config/herdr/herdr.sock`）。用户的工作流以 herdr 为主；`herdr tab` 指 herdr 自身的 workspace/tab，**不是 iTerm2 的 tab**。收到「在当前 herdr tab 里新建 pane」类请求时，直接走本技能，不要碰 iTerm2。

## 核心 workflow

1. **确认目标 pane**：
   ```bash
   herdr pane list      # 全部 pane，含 pane_id (w1:p3)、tab_id、cwd、focused
   herdr pane current   # 当前会话所在 pane
   ```
2. **分屏**（right = 左右分屏，down = 上下）：
   ```bash
   herdr pane split w1:p3 --direction right --cwd /path/to/project --no-focus
   ```
   返回新 pane_id。`--no-focus` 避免抢走用户当前焦点。
3. **在新 pane 里启动服务**：`send-text` 文本末尾带换行符即回车：
   ```bash
   herdr pane send-text w1:p4 'source .venv/bin/activate && exec openbiliclaw start
   '
   ```
4. **验证**：`herdr pane read w1:p4` 看输出（输出可能滞后，sleep 几秒再读）；对 Web 服务再用端口探活（`lsof -nP -iTCP:<port> -sTCP:LISTEN` + curl）做独立确认——pane read 拿不到内容时端口证据更可靠。

## 坑（Pitfalls）

1. **`send-text` 的选项参数无效**：`--text <txt> --press-enter` 和 `pane run <id> -- <cmd>` 在 0.9.1 都会把参数字面打进终端（报 `command not found: --text` 之类）。正确用法只有位置参数 `send-text <PANE_ID> <TEXT>` + 文本自带换行。如果 pane 里已打进错误命令，先 send 一条 `true` 类无害命令或按用户情况处理。
2. **herdr ≠ iTerm2**：两套系统并存。误在 iTerm2 里操作后要清理：关闭误建 session，并确认随 pane 启动的子进程（服务）已退出。iTerm2 AppleScript 分屏的正确语法是对 session 调 `split vertically <session> with profile "Default"`（vertical=左右），`create session with default profile` 不是合法调用。
3. **herdr 的 AppleScript 不可用**（它不是常规 macOS 自动化目标），一律走 CLI 子命令；`herdr <subcommand> --help` 有详尽用法。
4. `pane read` 返回 JSON，`result.text` 是终端内容；直接管道 tail 也行。

## 远程 machine 通道（2026-11-24 实测）

本机 herdr 可直接经已保存的 SSH machine 操控远端 herdr agent，无需先 `herdr --remote` 进 TUI：

```bash
herdr machine list                          # 拿 LABEL（第2列，如 A100）；注意不是 ssh 别名
herdr --machine A100 agent list             # 远端 agent 全列表（pane/状态/cwd/session）
herdr --machine A100 agent prompt w1:p4Y "指令" --wait --until idle --timeout 90000
herdr --machine A100 agent read w1:p4Y      # 回读远端 pane 输出验证
```

坑：
- `--machine` 只认 `machine list` 里的 label（如 `A100`），传 ssh 别名（`1data-a100`）报 `unknown machine`。
- 目标 pane 前台已不是 agent 进程（如 TUI 已退出）→ `agent_not_ready`；agent 处于 blocked → 提交被 `agent_blocked` 拒绝。
- `--wait` 等的是状态匹配不是回合完成；agent 本来就在 working 时，当前回合结束也可能匹配。发完用 `agent read` 回读确认真实响应。
- prompt 会把远端 pane 置为 focused（返回结果里 focused:true）。

## 相关技能

- `herdr-nvim`（用户自有，勿改）：herdr 的 nvim 侧栏插件排错。
