---
name: frp-tunnel-ops
description: frp 端口转发/反代（frps/frpc）配置、排障与大文件交付时使用。
---

# frp 隧道运维（本机 frpc ↔ 服务器 frps）

**何时用**：要给服务器（或公网）新增一条 frp 端口转发/反向代理；frpc 登录失败或公网端口不通；用 frp 交付大文件（分片下载）时。

本机常驻 frpc：launchd `~/Library/LaunchAgents/com.frp.frpc.plist`（`-c ~/.config/frp/frpc.toml`，serverAddr=A100 公网 IP:7000，proxies：socks-proxy 20808 / gitlab-ssh 12222 / socks5-jump 29080 / magpie 13425）。备用 `frpc_lighthouse.toml` 指向另一台 frps。

## 新增一条转发（独立配置，别动主配置）

1. 写一份 `~/.config/frp/frpc_<name>.toml`：

```toml
serverAddr = "<frps 公网 IP>"
serverPort = 7000
auth.token = "<与 frps 相同>"     # 从 frpc.toml grep 出来复用，不要硬编码新 token
log.level = "info"                # 不写 log.to 即打到 stdout，pane 里能直接看

[[proxies]]
name = "<name>"
type = "tcp"
localIP = "127.0.0.1"
localPort = 38021
remotePort = 38024
```

2. **remotePort 必须是 frps 宿主机上的空闲端口**：`ssh <frps-host> 'ss -lnt | grep :<port>'` 先确认。被本地服务（或 frps 上另一条 proxy）占用时 frps 拒绝注册，frpc 日志里 `start proxy` 失败——不要硬上。
3. 前台跑在用户可见的 herdr pane 里（`herdr pane send-text`，日志直接可见、Ctrl+C 即停），不要用 background=true 藏起来。
4. 三处验证：① frpc 日志 `login to server success` → `[<name>] start proxy success`；② frps 宿主机 `ss -lnt` 有 remotePort 监听 + `curl 127.0.0.1:<remotePort>` 通；③ 公网 `curl <公网IP>:<remotePort>` 通（需对方防火墙放行）；本机 `curl 127.0.0.1:<localPort>` 通。
5. **只保留一条转发路径**（用户明确要求）：切换方案后把旧的 frpc/文件服务停掉，别让多条 relay 并存。

## 排障

### frpc 登录失败：`dial tcp <IP>:7000: connect: can't assign requested address` / `i/o timeout`
- 先查路由：`route -n get <IP>`、`netstat -rn | grep <IP>`。macOS 上一条过期静态主机路由（`<IP>/32 → 已不可达的网关`）会让直连失败，报错就是 can't assign requested address 或 timeout。
- 修：`sudo route -n delete -host <IP>`（sudo 会弹密码，用户在终端输），删掉后走默认网关即可，和访问普通网站一致。删路由前不用管它是谁加的——LaunchAgents/rc 里 grep 不到就不会复发。
- 删完验证端口：`timeout 6 bash -c 'echo > /dev/tcp/<IP>/7000'`；仍 timeout 就是对方防火墙未放行（见下）。

### 公网端口不通
- **先确认 frpc 不是僵尸连接**：`lsof` 显示 ESTABLISHED 不代表隧道活着。frpc 的旧连接已死时，`~/.config/frp/frpc.log` 尾部全是 `dial tcp <IP>:7000: i/o timeout` 且日志 mtime 不再增长（loginFailExit 让它在首次失败后不再重试）。判据 = `nc -z <公网IP> <任一 remotePort>` 不通 + 日志刷 timeout；修 = `launchctl kickstart -k gui/$(id -u)/com.frp.frpc`（LaunchAgent `com.frp.frpc`），重启后用 `nc -z` 一个 remotePort 做功能验证（日志文件可能不刷新，别只盯日志）。
- **防火墙常按源 IP 白名单放行**：frps 宿主机 UFW/安全组里 7000 和 remotePort 往往只对几个固定源 IP 开放。家宽是运营商 CGNAT 时出口 IP 会漂移——查出口 IP 的服务显示的地址和真正到达服务器的源 IP 可能不同（按目的地/会话变化）。判别：服务器上 `dmesg -w` 抓 `[UFW BLOCK]` 同时本机发 `nc`，看日志里的 `SRC=` 实际是什么，把该 SRC 加进白名单（`ufw allow from <SRC> to any port <p> proto tcp`）。dmesg 会先整段吐出环缓冲区历史，BLOCK 时间戳要对照 `/proc/uptime` 判新旧，别把规则添加前的旧 BLOCK 当现行证据。
- 对方防火墙要放行 remotePort（公网入站）和 7000（本机 frpc 入站）。放行是逐端口的——只开 38022 时 38023/38024 都不通，别假设有大范围规则。
- 在 frps 宿主机上用公网 IP 自测可能因 NAT 回环返回 000，不能当证据；用 127.0.0.1 验证本地链路、用真正的外部机器验证公网。

### 带宽坑（最重要）
- 经 frpc 反代回本机（家用宽带上行）实测只有 **~200KB/s**；同样的文件在 frps 宿主机本地起 HTTP 服务直服是 **5~6MB/s**（23 倍差）。
- **要交付的大文件如果 frps 宿主机上已经有，直接在那边起 HTTP 服务、用已放行的公网端口对外，不要绕本机 frpc。** 绕路会把家用上行变成瓶颈。
- 先测再选：`curl -s -o /dev/null -w '%{speed_download}\n' --max-time 20 -r 0-10485760 <url>`。
- 下载端 `curl -sS` 看不到进度条：`-s` = silent 会抑制进度条（`-S` 只保留错误）。要进度就 `--progress-bar` 或去掉 `-s`。

## 在远程主机起常驻服务
- `ssh host 'nohup cmd &'` 在 ssh 会话退出时会被带走（服务瞬间消失）——用 `setsid nohup cmd > log 2>&1 < /dev/null &`，然后 `ss -lnt | grep <port>` 确认。
- 命令复杂时写成脚本 scp 过去再 `ssh host 'bash /tmp/x.sh'`，避免多层引号被吃。

## 大文件分片 HTTP 交付
- 文件服务用 `scripts/serve_files.py <dir> <port> <token>`：目录索引 + 每文件 Range 续传（206）+ token 路径 + 请求日志打到 stdout。
- 切分：`split -b 1G -d -a 3 bundle.tar bundle.tar.part-` → `bundle.tar.part-000`…；`sha256sum bundle.tar.part-* > bundle.tar.part.sha256`；下载端 `sha256sum -c` 校验。
- 整包一致性：`cat bundle.tar.part-0[0-9][0-9] | sha256sum` 与文档记录比对。**必须从原始 tar 切分**——把解包后的目录重新 tar 会因为 mtime 等元数据不同得到不同 sha256，和文档值对不上。
- 下载端命令：`curl -C - -O --progress-bar <base>/bundle.tar.part-001`（`-C -` 断点续传，断了重跑同一条即续）；并发用 `aria2c -x8 -s8 -c` 或 `xargs -P 4`。
