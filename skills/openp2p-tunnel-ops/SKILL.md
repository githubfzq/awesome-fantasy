---
name: openp2p-tunnel-ops
description: openp2p 本地转发连不上/SSH 超时/需重启 openp2p 时使用。
---

# openp2p 隧道运维与排障（macOS）

用户本机用 openp2p 把远端节点（oneaix-wsl、raspberryfzq、Office-reese 等）的 SSH/RDP 映射到本地端口，`~/.ssh/config` 里 `HostName localhost` + `Port <SrcPort>` 直连。

**现状：A100 已停用 openp2p（用户确认不再使用）——不要测/重启 openp2p 隧道。A100 带外入口 = `herdr --machine A100` 的 pane（见 herdr-pane-ops），公网转发走 frp（见 frp-tunnel-ops）。**

## 进程架构（重启前必读）

三层看门狗，逐 PID 杀永远杀不完：

```
launchd  /Library/LaunchDaemons/openp2p.plist  (KeepAlive=true)
  └─ openp2p -d      daemon，PPID=1，被 launchd 拉起
       └─ openp2p -nv   worker，被 daemon 拉起；真正持有监听端口
```

- 杀 worker → daemon 拉起新 worker；杀 daemon → launchd 拉起新 daemon。
- `pkill openp2p`（不带 -9）可能只杀掉 daemon，**旧 worker 残留占着端口**，新 worker 起不来，日志刷 `bind: address already in use`，进入半死状态（比原来更糟）。

## 正确的重启流程

```bash
sudo launchctl unload /Library/LaunchDaemons/openp2p.plist   # 先摘看门狗
sudo pkill -9 openp2p
ps aux | grep -i openp2p | grep -v grep                       # 确认零残留
sudo launchctl load /Library/LaunchDaemons/openp2p.plist      # 用 launchd 启回，勿手动 -d
```

注意：unload 状态下若手动跑 `openp2p -d`，之后再 `launchctl load` 会造成双 daemon 打架。

## 诊断阶梯（按序排查）

1. **核实 SSH 实际生效配置**（用户口述端口可能记错）：
   `ssh -G <host> | egrep '^(hostname|port|user) '`
2. **本地监听在不在**：`lsof -nP -iTCP:<port> -sTCP:LISTEN`
3. **banner 探测**（关键判别）：
   `nc -w 3 127.0.0.1 <port> </dev/null` — SSH 服务应立刻回 `SSH-2.0-OpenSSH_...`
   - 无监听 + Connection refused → 该转发未建立，去第 4 步看日志
   - 有监听但无 banner、主动发 `SSH-2.0-probe\r\n` 也无响应 → 隧道卡死（旧 worker 僵死），走上面的重启流程
   - 有 banner → 本地链路正常，问题在认证或远端 sshd
4. **看 worker 日志**（按当前 worker PID 过滤，旧 PID 的 LISTEN 记录是历史噪音）：
   ```bash
   ps -axo pid,ppid,command | grep 'openp2p -nv' | grep -v grep   # 拿当前 worker PID
   grep " <PID> " /usr/local/openp2p/log/openp2p.log | tail -50
   grep "LISTEN ON PORT tcp:<port>" /usr/local/openp2p/log/openp2p.log | tail -3
   ```
5. **`peer offline` 判读**：日志反复出现 `buildDirectTunnel/buildRelayTunnel ... error:peer offline` 且当前 worker 没有任何 TCP 监听 → **远端节点的 openp2p 客户端不在线**，本地怎么重启都没用，去远端机器重启 openp2p。
6. **config 映射**：`/usr/local/openp2p/config.json` 的 `Apps[]`（SrcPort/PeerNode/DstHost/DstPort）确认本地端口映射到哪个节点。

## Windows / WSL 节点停止与卸载

1. 先区分 WSL 内进程与 Windows 主机进程：在远端 WSL 检查 `pgrep -x -a openp2p`、`systemctl --user list-unit-files | grep -i openp2p` 和 `systemctl list-unit-files | grep -i openp2p`；再从 WSL 调用 Windows PowerShell 查询主机计划任务、服务和进程。WSL interop 可用时使用 `/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe`，不要把 Windows 主机任务误判成 WSL systemd 服务。
2. 若由计划任务或守护脚本启动，先读取任务的 `Actions.Execute`、`Actions.Arguments`，并检查 `Settings.Enabled`；按任务配置停止并禁用/注销启动项，然后停止 openp2p 进程，最后才清理脚本、快捷方式、配置和运行目录。
3. 验证任务已禁用或注销、进程不存在，再删除安装/配置目录。守护脚本会重启被杀的进程，先删文件可能造成半卸载或目录残留。
4. 远端 Windows 操作若返回 Access Denied，确认是权限边界后停止尝试文件删除；把已核实的任务名、脚本和安装路径交给用户在管理员 PowerShell 执行。不要仅凭查询成功就假定当前会话有权停止、禁用或卸载。

查询示例（在 WSL 调用 Windows PowerShell）：

```powershell
Get-ScheduledTask | Where-Object { $_.TaskName -match 'openp2p' } |
  Select-Object TaskName,TaskPath,State,@{n='Enabled';e={$_.Settings.Enabled}},Actions
Get-CimInstance Win32_Service | Where-Object { $_.Name -match 'openp2p' -or $_.DisplayName -match 'openp2p' }
Get-Process -Name openp2p -ErrorAction SilentlyContinue
```

## 关键路径

| 用途 | 路径 |
|---|---|
| launchd 服务 | `/Library/LaunchDaemons/openp2p.plist`（KeepAlive=true） |
| 二进制/配置 | `/usr/local/openp2p/openp2p`、`config.json` |
| worker 详细日志 | `/usr/local/openp2p/log/openp2p.log`（多 PID 混写，按 PID grep） |
| daemon 生命周期日志 | `/var/log/openp2p.out.log`（只有 start/stop，无隧道细节） |

## 快速检查脚本

`scripts/check-forward.sh <port>`：一条命令跑完监听、banner、日志、进程四项检查。

## 坑

- 重启后 worker 建立转发是逐条异步的，`LISTEN ON PORT` 可能要等几秒到几十秒；等 ~10s 再判定。
- 日志里旧 worker PID 的 `LISTEN ON PORT` 记录不代表当前状态，先看清楚当前 worker 的 PID。
- openp2p 进程以 root 运行，所有操作要 sudo；非交互环境拿不到 sudo 时把命令给用户跑。
