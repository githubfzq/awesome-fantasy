# 公网端口不通分层排查（防火墙已放行但仍连不上）

适用：服务端防火墙/UFW 已配置放行，但客户端 TCP 连接超时。按链路从外到内逐层取证。

## 0. 先做对照实验，排除客户端侧

- `ping <server>` 通 + `nc -z -G 5 <server> <port>` 超时 → TCP 层被丢包（服务没起会是 RST/refused 而非 timeout）。
- 对照：`nc -z www.baidu.com 443` 等国内站点直连通 → 本机直连网络没问题，问题在服务器方向。
- 多端口对比（22/80/443/业务端口/已知正常的 frp 端口）全 timeout → 整台机器入向 TCP 被挡，不是某个端口配置错。

## 1. 分层定位：包有没有到服务器？

在服务器上开内核日志监听（需 root；可借 herdr 远程 pane 让用户输一次密码）：

```bash
sudo sh -c "dmesg -w > /tmp/ufw_watch.log 2>&1" &
```

然后客户端发探测，再读日志：

- 出现 `[UFW BLOCK] ... SRC=<ip> DST=<内网ip> ... DPT=<port>` → 包到了服务器，被本机防火墙挡。
  - 比对 `SRC` 与白名单里的 IP：**CGNAT 家宽出口 IP 会漂移**（查 IP 服务显示的地址 ≠ 实际到达服务器的源 IP，按目的地/会话变化），白名单失配是最常见的“已放行仍不通”。
  - 对照 `ufw status`（读内核实际规则，不是配置文件）确认规则在且匹配；仍被挡则查 BLOCK 时间戳是否在规则添加之前。
- 日志里完全没有本机探测记录（而其它扫描器的 BLOCK 正常出现）→ 包没到，挡在更外层（云安全组/运营商/路由）。

## 2. 时间戳判新旧

`dmesg -w` 先整段吐出环缓冲区历史再 follow。BLOCK 行的 `[1238061.13]` 是内核 uptime 秒数，对照 `cat /proc/uptime` 算差值，避免把规则添加前的旧 BLOCK 当现行证据。

## 3. 修复后验证 + 收尾

- 逐端口 `nc -z` 复测；应用层再验（如 FTP 取 banner）。
- 关掉临时监听：`sudo pkill -f "dmesg -w"`。
- CGNAT 漂移治标不治本：要么补新出口 IP、要么放行整段池（共享池安全性下降），要么去掉源限制+强密码。

## 4. FTP 专项：防火墙通了还有两个坑

- **被动端口按需开启**：vsftpd 空闲时不在 30000-31000 监听，`nc -z` 探这些端口超时是正常现象，不能当故障证据。
- **NAT 后的 PASV 地址**：vsftpd 必须配 `pasv_address=<公网IP>`（否则 PASV 响应返回内网 IP，控制通道通、数据通道挂）；`pasv_min_port/pasv_max_port` 要与放行端口段一致。改后 `systemctl restart vsftpd`。
- 公网 IP 若是 NAT 映射到内网（BLOCK 行的 DST 显示内网 IP），防火墙白名单、PASV 地址都要按公网侧配。
