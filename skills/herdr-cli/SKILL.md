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
5. **用 pane read 查服务是怎么起的**：终端里跑的服务（docsify serve、http.server 等）会把完整启动命令和端口打在 pane 里，`herdr pane read <pane_id> | tail -c 2000` 就能拿到目录与端口，不必猜或去翻进程表。查「本机哪个站点在跑、它的入口文件是哪个」时这是最快的入口。

## 坑（Pitfalls）

1. **`send-text` 的选项参数无效**：`--text <txt> --press-enter` 和 `pane run <id> -- <cmd>` 在 0.9.1 都会把参数字面打进终端（报 `command not found: --text` 之类）。正确用法只有位置参数 `send-text <PANE_ID> <TEXT>` + 文本自带换行。如果 pane 里已打进错误命令，先 send 一条 `true` 类无害命令或按用户情况处理。
2. **herdr ≠ iTerm2**：两套系统并存。误在 iTerm2 里操作后要清理：关闭误建 session，并确认随 pane 启动的子进程（服务）已退出。iTerm2 AppleScript 分屏的正确语法是对 session 调 `split vertically <session> with profile "Default"`（vertical=左右），`create session with default profile` 不是合法调用。
3. **herdr 的 AppleScript 不可用**（它不是常规 macOS 自动化目标），一律走 CLI 子命令；`herdr <subcommand> --help` 有详尽用法。
4. `pane read` 默认直接输出终端纯文本（不是 JSON，勿直接 `json.loads`）；若需兼容可能返回 `result.text` JSON 的版本，先检查首字符是否为 `{` 再决定按纯文本还是 JSON 解析，日常直接读取输出末尾即可。
5. **定位「本窗格/当前 tab」不要信进程环境变量**：hermes gateway 等长驻进程继承的 `HERDR_PANE_ID`/`HERDR_TAB_ID` 是启动时的旧值，可能指向别的 tab。以 `herdr pane list` 里 `focused=true` 的 pane（用户正在看的，通常伴随 agent_status=working）为准再分屏；分屏后回读 pane list 确认新 pane 的 tab_id 与该 tab 一致。
6. **pi TUI 里 send-text 多行文本不会自动提交**：长文本进 bracketed paste，全落在输入框，session jsonl 迟迟不创建、状态栏 0.0% 就是此状。补 `herdr pane send-keys <pane> enter` 才提交；提交后出现 `Working...` 与 token 计数即确认。

## 相关技能

- `herdr-nvim`（用户自有，勿改）：herdr 的 nvim 侧栏插件排错。
