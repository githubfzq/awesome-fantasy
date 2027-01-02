---
name: herdr-pane-ops
description: 在 herdr 终端工作区分屏/启动服务/操作 pane 时使用；勿混 iTerm2。
agent_created: true
---

# herdr pane 操作（herdr-pane-ops）

herdr（`/opt/homebrew/bin/herdr`）是独立于 iTerm2 的终端 workspace 管理器。**用户说"herdr tab"、"当前 herdr 会话"时指的是 herdr 自己的 pane 树，不要去操作 iTerm2**（两者同时运行且 iTerm2 里也有叫 herdr 的 tab，极易混淆——2026-10-29 实际误操作过一次：在 iTerm2 里 split 并启动了服务，用户纠正后全部回滚重来）。

## 判别：目标在哪个多路复用器

1. `herdr status` — server running 说明 herdr 活跃；`herdr pane list` 能看到带 `agent: hermes`、`cwd` 与当前会话匹配的 pane，即为目标环境。
2. **只认 herdr 的 pane id（形如 `w1:p3`）**，不要用 iTerm2 AppleScript。
3. 如果上一轮误在 iTerm2 操作过，先回滚：关闭误建 session（`close session N of tab`）、确认其拉起的进程已退出，再在 herdr 里重做。**同样不要用 `osascript -e 'tell application "iTerm2" to create window/tab'` 新建窗口或标签来跑诊断命令**（2026-11-26 实际误操作过一次：为复现 `hermes --tui` 报错而在 iTerm2 新建窗口，被用户纠正）。诊断一律在现有 herdr pane 里做，或读现有 pane 内容；只有用户明确要你新开窗口时才动窗口结构。

## 常用命令（herdr 0.9.1 实测语法）

```bash
herdr pane list                      # 全部 pane（JSON），看 pane_id / tab_id / focused / cwd
herdr pane current                   # 当前会话所在 pane
herdr pane split <PANE_ID> --direction right --cwd <path> --no-focus   # 右侧分屏
herdr pane send-text <PANE_ID> '<command>
'                                   # 发命令；文本末尾带换行即回车
herdr pane read <PANE_ID>            # 读 pane 当前输出（JSON）
herdr pane send-keys <PANE_ID> enter # 补发回车
herdr pane layout                    # 各 pane 的 rect（x/y/w/h），把“右下/右上窗格”映射成 pane_id
```

用户按**位置**称呼 pane（“右侧窗格”“右下窗格”）时，别靠猜：`herdr pane layout` 返回每个 pane 的 `rect`（x,y,width,height），右下列 = x 最大且 y 最大那个，右上同理（例：左 p14 占整列，右上 p15、右下 p16）。位置定下后再用 `herdr pane list` 确认 cwd/title 与预期一致。

## 坑

0. **herdr pane 进程被 macOS「本地网络」权限拦**（2026-11-08 实测）：pane 里跑的进程连局域网设备报 `No route to host`，同一时刻用户前台终端同代码全通——herdr 不在前台终端派生链上，pane 进程拿不到本地网络授权。需要连局域网服务（adb、SSH 到 LAN 设备、自定义端口探测）时：让用户在自己终端跑，或由前台 python 起回环隧道让目标工具只碰 127.0.0.1。详见技能 android-wireless-adb。

1. **`herdr pane run <ID> -- 'cmd'` 和 `send-text --text ... --press-enter` 都不对**（该版本）：run 的 `--` 会被当作 shell 命令字面执行（`zsh: command not found: --`）；send-text 只接受位置参数 `<PANE_ID> <TEXT>`，换行符即回车。
2. send-text 发长命令可能被终端 readline 折行显示，但内容完整到达；验证以 `pane read` 输出和端口/进程探活为准，别只看渲染。
3. `pane read` 返回 JSON（`result.text`）；日志刷得快时 content 可能短暂为空，稍等再读。
4. 启动服务后不要只看 pane 输出确认——用 `lsof -iTCP:<port>` + curl 探活拿硬证据（本会话验证：服务日志正常滚动但 read 抓不全）。
5. venv 项目在 pane 里启动：`source .venv/bin/activate && exec <cmd>`，`exec` 让服务成为 pane 主进程，Ctrl+C 即停、不留孤儿。
6. **send-text 嵌套引号会被两层 shell 吃掉**：向 pane 传 `adb shell "cmd | grep -E \"x\""` 这类双层转义，内层引号到达时已破碎——命令执行了但输出恒为空，极易误判成"手机没日志"。正确姿势：把管道放到 Mac 侧执行，如 `adb shell logcat -d -t 80 2>&1 | grep adbd | tail -10`（`shell` 后不跟引号包整体）；ssh 远程命令同理。判别：同一命令不经 pane 直接跑一次对比输出。
6b. **`--machine` 远程 pane 的 send-text 末尾换行不提交执行**：`herdr --machine <m> pane send-text <ID> '<cmd>\n'` 只把命令摆在提示符上（process-info 仍是 shell），须再补一条 `herdr --machine <m> pane send-keys <ID> enter` 才执行。执行后用目标机 ss/ps 验证，不要只看 read。

6c. **远程 pane 常是 fish shell**：不要直接发 bash 语法（`for i in 1 2 3; do ...; done`、heredoc、`$?`）——fish 报 `do: command not found` / `No matches for wildcard`，命令静默失败。需要循环/复杂逻辑时用 `bash -lc '...'` 包一层，或把脚本 scp 到目标机再跑单行命令。
6d. **连发 send-text 不回车会首尾相接**：上一条没 send-keys enter，下一条 send-text 会直接拼在同一行提示符上，最终执行的是拼接后的乱命令（看似发了多条，实际都没跑）。每条命令必须 send-text → send-keys enter → 等 prompt 回来（pane read 尾部看到提示符）再发下一条。
6e. **Mac→A100 ssh 被跳板拒（Too many authentication failures）时的备用通道**：可复用 herdr 自己的 ControlMaster：从 `pgrep -fl herdr` 的 ssh argv 抄 `-F <herdr config> -S /tmp/hssh-501/<sock>`，`ssh -F <cfg> -o ControlPath=/tmp/hssh-501/<sock> -o ControlMaster=no -T 1data-a100 '<cmd>'` 直接拿 stdout（scp 同理）；socket 随 herdr 重连会失效，失效就退回 pane 通道。
7. **pane read 输出形态不稳定**：有时直接返回 pane 纯文本，有时是 JSON 包络（`result.text`）；重定向到文件后用 grep/tail 解析，不要硬依赖 json.load。
8. **pane 里拉 GitHub Releases 常因无代理环境变量超时**：pane 的 shell 默认不带 `http_proxy`/`https_proxy`，直连 `github.com:443` 报 `curl: (28)`，而带代理的终端同 URL 正常。在目标 pane 里先 `export https_proxy=http://127.0.0.1:7899 http_proxy=http://127.0.0.1:7899 ALL_PROXY=http://127.0.0.1:7899` 再执行 brew/git/curl（export 在该 pane 后续命令中持续生效）。

## 远程 machine（`herdr --machine <m>`）

- 机名用 `herdr machine list` 里的名字（A100/3090/3090_2 等），不是 ssh 别名——`herdr --machine 1data-a100` 会报 unknown machine。
- 用户惯例：各机器上跑技能盘点/同步类 Hermes 会话时，放 misc workspace 下名为 `skill` 的标签页（tab list 看 label）；3090 上 hermes --tui 启动失败的环境修复见 devops/hermes-skill-sync。
- 远程机器的 pane：`herdr --machine <m> pane list` 返回 JSON，按 `terminal_title` / `cwd` / `tab_id` 过滤定位（例：标题 `tufw` 的 pane 就是 UFW TUI）。用户按“machine → tab → pane 标题”报坐标时照此找。
- 读 TUI 界面（tufw、nvitop 等）直接 `herdr --machine <m> pane read <ID>` 抓屏，不要发按键去操作界面。
- **一次性远程命令优先直接 ssh 别名，别走 pane send-text**：`herdr machine list` 的 host 列对应 ~/.ssh/config 里的别名，单条命令 `ssh <别名> '<cmd>'` 直接拿 stdout，比 send-text+send-keys+read 可靠。**别用裸 IP 直连**——内网机器直连会超时，别名才带 ProxyJump。
- **SSH 不通时 pane 才是带外入口**：在远程机器的 shell pane 里发诊断命令（配 `send-keys enter`，见坑 6b）。sudo 命令同样让用户在该 pane 输密码；输入一次后该 pane 的 sudo 时间戳可复用一段时间，后续多条 sudo 命令可直接连发。
- 收尾别留后台监听：`sudo pkill -f "dmesg -w"` 之类把临时抓包/监听进程杀掉。

## 需要密码 / sudo 或 GUI 交互的任务（用户在 pane 里操作）

1. **先定位目标 pane**：`herdr pane list` 里 `focused:true` 且带 `agent: hermes`、标题匹配当前会话主题的是你自己所在的 pane；用户说的"左侧终端"通常指同一 `tab_id` 下另一个不带 agent 的 shell pane。
2. **密码由用户自己输，不要经手**：send-text 发出带末尾换行的 `sudo ...` 命令，`pane read` 确认底部出现 `Password:` 后明确提示用户去该 pane 输密码；再用有界循环（每 10s 读一次，限 10~12 次）等提示消失，不要在没等到密码时盲目连发后续命令。sudo 时间戳缓存几分钟就会过期，下一条 sudo 仍可能再次要求密码——每次发完都确认是否又停在 `Password:`。
3. **命令末尾必须带换行**：漏掉换行只把命令摆在提示符上不执行，用 `herdr pane send-keys <ID> enter` 补回车即可；bash `$'...\n'` 写法传换行可靠。
4. **系统安装器类 GUI 流程验证落地靠文件系统/包收据，不靠屏幕**：如 `xcode-select --install` 弹出独立 GUI 程序等待用户点击，可用 `du -sh /Library/Updates/<id>` 看下载目录增长、用 `pkgutil --pkg-info=<pkgid>` 确认安装版本（完成后临时目录自动清空）。本机 shell 默认无「辅助功能」权限，`osascript` 读 System Events 弹窗文字会报 `-1728`，不要反复重试。

## 停止服务与 pane 生命周期

1. **Ctrl+C 用 send-keys，不是 send-text**：`herdr pane send-keys <PANE_ID> ctrl+c`。send-text 发 `C\n` 只是字面字符，不会被解释为中断信号。
2. **pane id 会失效**：服务进程退出后 pane 可能随之消失（`pane_not_found`），且下次 split 的 id 会变（如 w1:p4 → w1:p5）。重操作前**必须重新 `herdr pane list`**，不要复用记忆里的旧 id。
3. 停止确认：`lsof -nP -iTCP:<port> -sTCP:LISTEN` 无输出即端口已释放。

## Agent 检测与状态故障排查

1. 按顺序检查：`herdr status`、`herdr pane list`、`herdr agent list`、`herdr integration status`。从 pane list 记录准确 pane ID，再用 `herdr pane process-info --pane <ID>` 查看前台进程链；不要从另一个 shell 的 `$HERDR_*` 环境变量推断目标 pane 的环境，因为那只反映当前 shell。
2. 对已识别的 agent 用 `herdr agent explain <TARGET> --json` 查看 manifest、匹配规则和状态证据。对未识别 pane，`agent explain <pane-id>` 会返回 `agent_not_found`；用 `herdr agent explain --file <PATH> --agent <LABEL> --json` 可针对捕获到的屏幕文本检查规则。查看 `~/.local/state/herdr/agent-detection/remote/<agent>.toml` 和 server log 中 manifest 更新错误，分清进程识别失败与状态规则未匹配。
3. 先验证上报通路：对隔离的测试 pane 用 `herdr pane report-agent <ID> --source <unique-source> --agent <label> --state idle --seq <increasing-number>`，再读 `herdr agent list` 和 `herdr pane get <ID>`。上报成功只证明 API 通路有效，不证明目标 agent 的 integration 已加载或会持续上报；每个 source 的 seq 必须递增。
4. Hermes 使用 `herdr integration install hermes` 更新/启用插件，之后确认 `herdr integration status` 与 Hermes 插件配置、启动日志。查看插件代码确认它实际注册并上报哪些 lifecycle hooks；会话 ID 上报不等于状态上报。若需要改插件，先确定可用的 lifecycle hooks 和语义，再用 `on_session_start`、LLM 调用前后等事件报告真实状态；只有真实退出时才 release。
5. 运行中的 shell 若包着多层 launcher（例如 Python 启动 Node TUI），将 `pane process-info` 的 argv、屏幕内容和 manifest 规则交叉核对。调用 `herdr agent start <NAME> --kind hermes --pane <ID> --timeout ... -- --tui` 做隔离探测时，超时只证明当前识别路径未满足 readiness，不足以单独归因于 manifest 或 integration。

**证据边界：**刷新 manifest、安装 integration、单次手动 report 或隔离启动失败，都不能单独算修复。必须看到目标 pane 出现在 `herdr agent list`、`herdr pane get` 显示正确状态，并验证真实会话状态转换能持续更新，才报告完成。若没有工作方案，保留未解决结论，不把失败尝试写成建议。

## 0.9.5 新能力（2026-11-01 实测）

## hermes agent 检测修复（2026-12-22 排查定案）

症状：herdr pane 里 `hermes --tui` 在 `herdr agent list` 不可见、`agent_status=unknown`、插件的 session 上报也丢。根因有两层，必须同时修：

1. **进程识别**：herdr 靠 pane 前台进程认 agent（屏幕 manifest 只管状态）。hermes 启动器 2026-11-26 改成 `python3 -I -c <blob> --tui`（再拉起 node Ink UI）后进程名是 python3.14，认不出。修法=官方 hint：启动时带 `HERDR_AGENT=hermes`（注意：静止进程不触发采样，别用 sleep 验证，用有输出的进程）。已在 ~/.zshrc 加 pane 内限定函数：`if [[ $HERDR_ENV == 1 ]]; then hermes() { HERDR_AGENT=hermes command hermes "$@"; }; fi`。
2. **插件 pane 身份**：session 实际跑在共享 gateway 进程（TUI 也是，terminal 工具 PPID=gateway），gateway 无 HERDR_* env，herdr-agent-state 插件的 `_pane_id()` 读不到就静默 return。修法：config 加 `terminal.client_env_passthrough: [HERDR_ENV, HERDR_PANE_ID, HERDR_BIN_PATH, HERDR_SOCKET_PATH]`（client_env 在 session.create 时冻结，旧 session 不含——须新会话），插件改从 `agent.session_client_env.session_env()` 读（hook worker 有 copy_context，可读）。

排障要点：
- herdr 会**静默丢弃**未被识别 pane 的 report-agent/report-agent-session——手动上报测试前必须先让 pane 被识别（HERDR_AGENT hint）。
- 验证链路：`herdr agent explain --file <screen.txt> --agent hermes --json` 试 manifest 规则；`herdr pane process-info --pane <id>` 看 herdr 眼里的前台进程；`~/.local/state/herdr/agent-detection/remote/hermes.toml` 是 hermes 屏幕规则（OSC 标题 ⏳=working ✓=idle ⚠=blocked）。
- 改插件/配置后须重启 gateway 才生效（插件在 gateway 启动时 import）；`hermes gateway restart` 会杀死正在执行的会话，用 nohup detached 脚本延迟执行。
- hermes 状态检测不吃上报：状态来自 OSC 标题规则，集成只报 session id（resume 用）。

- **agent 子命令是自动化正道**：`herdr agent list`（JSON，含每个 agent 的 `agent_session.value` 会话 ID 和 resume 终端标题）、`herdr agent prompt <TARGET> <TEXT> --wait --until idle|done`（提交 prompt 并等状态）、`herdr agent wait/read/send-keys/attach`。比裸 pane send-text + read 更可靠——prompt 有 blocked 检测（agent_blocked 时拒绝提交，防止打进权限弹窗）。
- **integration**：`herdr integration install <agent>` 装 18+ agent 的状态上报/原生会话恢复钩子；`herdr integration status` 看安装/过期。本机现状：hermes current v5；claude/codex/cursor outdated（要 `herdr integration install` 重装升级）。
- **会话 ID 直接可读**：`agent list` 的 `agent_session`（source 如 herdr:hermes）+ 终端标题就是 resume 命令（如 `hermes --resume 20261030_014934_67cf12`）。这是跨工具复用对话的关键接口——Paseo 等其他环境接力时从此取 ID。
- **worktree**：`herdr worktree create/open/remove` 管 git worktree 工作区。
- **状态机**：idle/working/blocked/done/unknown；blocked 判定刻意保守（只认已知批准 UI），误判 idle 时不要盲发输入。
- **更新**：brew 装的 herdr 不能用 `herdr update --handoff`（走 brew upgrade）。

## 长时命令的默认执行位置（用户 2026-12-24 约定）

长时命令（上传/传输/打包/大文件校验等）要在**与 Hermes TUI 同 tab 的那个普通 shell pane**（本机通常是 `w1:p15`）里跑，让用户能直接看到进度；不要只放在自己的 terminal 后台会话里。发之前先 `herdr pane list` 确认 pane id（id 会随 pane 增删变化，别用记忆里的旧 id）。短命令/探测仍用 terminal 工具；确实无需用户关注的长任务才用 background=true。

## 验证清单

- [ ] `herdr pane list` 确认新 pane 在正确的 tab、cwd 正确
- [ ] send-text 后 `pane read` 看到命令被执行（或报错）
- [ ] 服务端口 lsof + curl 探活通过
- [ ] 若之前误操作过 iTerm2：确认已回滚干净