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
3. 如果上一轮误在 iTerm2 操作过，先回滚：关闭误建 session（`close session N of tab`）、确认其拉起的进程已退出，再在 herdr 里重做。

## 常用命令（herdr 0.9.1 实测语法）

```bash
herdr pane list                      # 全部 pane（JSON），看 pane_id / tab_id / focused / cwd（不含 tab 名称）
herdr tab list                       # tab_id → label（arch/jev/data…），按名字找方向 tab 用这条
herdr pane get <PANE_ID>             # 单 pane 全字段（含 agent_session 会话 ID）
herdr pane layout --pane <PANE_ID>   # 该 pane 所在 tab 的分屏几何（每条 pane 的 rect）；left=最小 x
herdr pane current                   # 当前会话所在 pane
herdr pane split <PANE_ID> --direction right --cwd <path> --no-focus   # 右侧分屏
herdr pane send-text <PANE_ID> '<command>
'                                   # 发命令；文本末尾带换行即回车
herdr pane read <PANE_ID>            # 读 pane 当前输出（JSON）
herdr pane send-keys <PANE_ID> enter # 补发回车
```

## 坑

0. **herdr pane 进程被 macOS「本地网络」权限拦**（2026-11-08 实测）：pane 里跑的进程连局域网设备报 `No route to host`，同一时刻用户前台终端同代码全通——herdr 不在前台终端派生链上，pane 进程拿不到本地网络授权。需要连局域网服务（adb、SSH 到 LAN 设备、自定义端口探测）时：让用户在自己终端跑，或由前台 python 起回环隧道让目标工具只碰 127.0.0.1。详见技能 android-wireless-adb。

1. **`herdr pane run <ID> -- 'cmd'` 和 `send-text --text ... --press-enter` 都不对**（该版本）：run 的 `--` 会被当作 shell 命令字面执行（`zsh: command not found: --`）；send-text 只接受位置参数 `<PANE_ID> <TEXT>`，换行符即回车。
1b. **单引号里的 `\n` 不会回车**（2026-12-01 实测）：`herdr pane send-text <ID> 'cmd\n'` 把反斜杠+n 当字面字符送进 pane，fish 里连命令一起当成一个词，报 `Failed to spawn: cmd\nenv`。要真回车用 bash ANSI-C 引用 `herdr pane send-text <ID> $'cmd\r'`（`\r` 比 `\n` 更稳），或省略末尾换行后补 `herdr pane send-keys <ID> enter`。派错后先 `pane read` 看有没有报错提示符，别以为命令已执行；pane 里残留的未执行错字行先清掉再重发（下一条 send-text 以 `$'\x03'` 开头，或先 `send-keys <ID> ctrl+c`），否则旧残行会与新命令混着执行。
1c. **opencode 启动命令末尾别带 `TUI` 之类的位置参数**（2026-12-09 实测）：`opencode --model <id> TUI` 会把 TUI 当作工作目录参数，报 `Failed to change directory to <cwd>/TUI`，命令不执行。要进 TUI 就裸发 `opencode --model <id>`（或 `env -u PYTHONPATH uv run --no-sync opencode -m <id>`），不需要任何额外参数；send-text 后 `pane read` 看到这条报错就补发不带 TUI 的完整命令。
2. send-text 发长命令可能被终端 readline 折行显示，但内容完整到达；验证以 `pane read` 输出和端口/进程探活为准，别只看渲染。
3. `pane read` 返回 JSON（`result.text`）；日志刷得快时 content 可能短暂为空，稍等再读。
4. 启动服务后不要只看 pane 输出确认——用 `lsof -iTCP:<port>` + curl 探活拿硬证据（本会话验证：服务日志正常滚动但 read 抓不全）。
5. venv 项目在 pane 里启动：`source .venv/bin/activate && exec <cmd>`，`exec` 让服务成为 pane 主进程，Ctrl+C 即停、不留孤儿。
6. **send-text 嵌套引号会被两层 shell 吃掉**：向 pane 传 `adb shell "cmd | grep -E \"x\""` 这类双层转义，内层引号到达时已破碎——命令执行了但输出恒为空，极易误判成"手机没日志"。正确姿势：把管道放到 Mac 侧执行，如 `adb shell logcat -d -t 80 2>&1 | grep adbd | tail -10`（`shell` 后不跟引号包整体）；ssh 远程命令同理。判别：同一命令不经 pane 直接跑一次对比输出。
7. **pane read 输出形态不稳定**：有时直接返回 pane 纯文本，有时是 JSON 包络（`result.text`）；重定向到文件后用 grep/tail 解析，不要硬依赖 json.load。
7b. **回答「某个 agent 做完的任务完成没有 / 产物在哪」要查磁盘产物，别从 agent pane 的 TUI 输出重建**：OpenCode 等 TUI 的 `pane read` 常常只回侧栏碎片、读不全对话。直接查构建脚本的 logs/、输出目录、`docker images`、summary json 等落盘证据——产物在即完成，细节从日志和 summary 里拿。
8. **`herdr pane list` 不带 tab 名称，也不含左右位置**：用户按「某方向 tab + 左侧/右侧窗格」指位置时，先 `herdr tab list` 把 tab_id 映射成 label，再 `herdr pane layout --pane <该 tab 任一 pane>` 读各 pane 的 rect（left = 最小 x）。`pane layout` 只认 `--pane` / `--current`，传 `--tab` 报 unknown option。
9. **pane 列表里的 opencode agent_session 可能是已退出会话的残留**：TUI 已退出、pane 停在 shell 提示符时，`pane list` / `agent list` 仍可能挂着上一条 agent_session 与 idle 状态。重开或新建会话前先 `herdr pane read <ID> | tail -c 1500` 确认末行是 shell 提示符而非 TUI；在提示符上 send-text `env -u PYTHONPATH uv run --no-sync opencode -m <model>` 得到的即是全新会话，不要加 `--continue`（它接的是全局最新会话）。
10. **tab 会随最后一个 pane 关闭而消失，要重建才能继续用**（2026-12-09 实测）：把某方向 tab 里的会话 pane 全部 `pane close` 后，该 tab 本身一并消失（`pane move --tab <旧tab>` 报 `tab_not_found`）。想在该方向继续开会话时：先 `herdr tab create --workspace w1 --label <方向名> --cwd <路径>` 建新 tab（选项是 `--label` 不是 `--name`），再 `herdr pane move <PANE> --tab <新tab全id> --split right` 把已起好的会话 pane 移进去——move 的 `--tab` 只认 `w1:tXX` 全形态，传裸 label 同样 `tab_not_found`。注意 `pane split` 产出的 pane 生在**源 pane 所在 tab**，跨 tab 归位必须 move。
10b. **`pane current` 是本 agent 会话所在 pane，不是用户眼前的 tab**：agent 会话常挂在与用户焦点不同的 tab，直接 `pane split $(pane current)` 会把新 pane 开到另一个 tab，用户在自己 tab 里看不到。给用户开服务窗格时，先从 `pane list` 找 focused 的 pane（代表用户当前 tab），从它上面 split；split 后用 `herdr pane get <新ID>` 核对 `tab_id` 等于目标 tab，错了用 `herdr pane move <ID> --tab <w1:tXX> --split right` 归位（move 不断服务进程）。

10c. **跨 tab 归位用 `pane move`，服务进程不中断**：`herdr pane move <PANE> --tab <w1:tXX> --split right` 把已在跑的 pane 移到目标 tab 右侧（实测一次成功，监听端口与 HTTP 响应均保持）。移动前先 `herdr pane get <PANE> | grep tab_id` 确认现在在哪个 tab —— `pane split` 生成的 pane 生在**源 pane 所在 tab**，agent 的 `pane current` 可能在另一个 tab，用户在自己 tab 里就看不到。归位后用 `herdr pane layout --pane <PANE>` 读 rect 确认位置，向用户汇报时给 pane id。

## 重启 pane 里的前台服务

改完站点文件需要重启服务时，走「杀进程 → 回命令」而不是 ctrl+c：

1. `ss -ltnp | grep <port>` 拿到 PID，`kill <PID>`（发 SIGTERM，进程组内的子进程一起退）。
2. `herdr pane read <PANE_ID>` 看 pane 是否已回到 shell 提示符（输出末尾会出现 `terminated by signal SIGTERM` 与新提示符）。
3. `herdr pane send-text <PANE_ID> '<原启动命令>\n'` 重发。
4. `ss -ltnp | grep <port>` 确认新 PID 已监听。

直接在终端 kill 不会让 pane 里的服务复活，但 pane 本身会回到可交互状态，比 send-keys ctrl+c 稳。

**不知道原启动命令时，先查 fish 历史**：`grep -a "关键词" ~/.local/share/fish/fish_history`（`-a` 必加，历史里有控制字节会被 grep 当二进制跳过）。用服务名、端口、脚本名当关键词，能直接命中带完整 venv/环境变量/参数/tee 日志路径的原始命令，不要凭记忆重拼。用户 shell 是 fish 时 `source .venv/bin/activate` 不可用，长命令用 `bash -c '...'` 包一层再 send-text（嵌套引号用单引号+`'"'"'` 转义，或内层全部用 `;` 串联避免子 shell 引号问题）。启动后验证：`ss -ltnp | grep <port>` + `curl -s -o /dev/null -w "%{http_code}" http://localhost:<port>` 返回 200。

## 停止服务与 pane 生命周期

1. **Ctrl+C 用 send-keys，不是 send-text**：`herdr pane send-keys <PANE_ID> ctrl+c`。send-text 发 `C\n` 只是字面字符，不会被解释为中断信号。
2. **pane id 会失效**：服务进程退出后 pane 可能随之消失（`pane_not_found`），且下次 split 的 id 会变（如 w1:p4 → w1:p5）。重操作前**必须重新 `herdr pane list`**，不要复用记忆里的旧 id。
3. 停止确认：`lsof -nP -iTCP:<port> -sTCP:LISTEN` 无输出即端口已释放。

## 0.9.5 新能力（2026-11-01 实测）

- **agent 子命令是自动化正道**：`herdr agent list`（JSON，含每个 agent 的 `agent_session.value` 会话 ID 和 resume 终端标题）、`herdr agent prompt <TARGET> <TEXT> --wait --until idle|done`（提交 prompt 并等状态）、`herdr agent wait/read/send-keys/attach`。比裸 pane send-text + read 更可靠——prompt 有 blocked 检测（agent_blocked 时拒绝提交，防止打进权限弹窗）。给 opencode 派任务前先确认 pane 里是交互式 TUI 而非 `opencode run`：用户要求能在 TUI 中人工介入控制，命令行直传的会话要返工重开；裸 `opencode run` 还会因 omo 默认 agent 是 subagent 报 `default agent "build" is a subagent`，TUI 加 `--agent 'Sisyphus - ultraworker'` 或交互式启动则无此问题。
- **integration**：`herdr integration install <agent>` 装 18+ agent 的状态上报/原生会话恢复钩子；`herdr integration status` 看安装/过期。本机现状：hermes current v5；claude/codex/cursor outdated（要 `herdr integration install` 重装升级）。
- **会话 ID 直接可读**：`agent list` 的 `agent_session`（source 如 herdr:hermes）+ 终端标题就是 resume 命令（如 `hermes --resume 20261030_014934_67cf12`）。这是跨工具复用对话的关键接口——Paseo 等其他环境接力时从此取 ID。
- **worktree**：`herdr worktree create/open/remove` 管 git worktree 工作区。
- **状态机**：idle/working/blocked/done/unknown；blocked 判定刻意保守（只认已知批准 UI），误判 idle 时不要盲发输入。两个已知偏差：① agent 在等子代理后台任务时显示 idle，但 pane 内容有「等待子代理完成通知 / Do NOT poll」——这是编排中的主动等待，属运行中，不要注入指令；② 某些前台进程形态下状态恒 idle，判定一律以 `pane read` 实际输出为准。
- **pane 回收**：已转接/已完成使命的会话 pane，先 send-keys ctrl+c 退出 TUI 回到 shell 提示符，再 `herdr pane close <PANE_ID>`；活服务 pane 与运行中的 agent pane 不回收。
- **更新**：brew 装的 herdr 不能用 `herdr update --handoff`（走 brew upgrade）。

## 验证清单

- [ ] `herdr pane list` 确认新 pane 在正确的 tab、cwd 正确
- [ ] send-text 后 `pane read` 看到命令被执行（或报错）
- [ ] 服务端口 lsof + curl 探活通过
- [ ] 若之前误操作过 iTerm2：确认已回滚干净