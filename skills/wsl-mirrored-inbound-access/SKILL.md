---
name: wsl-mirrored-inbound-access
description: Use when LAN hosts can't reach a WSL service.
version: 1.1.0
author: Hermes Agent
license: MIT
platforms: [linux, windows]
metadata:
  hermes:
    tags: [wsl, firewall, networking, sshd]
    related_skills: [windows-interop-from-wsl]
---

# WSL mirrored 模式下局域网访问不通

## When to Use

- 局域网/另一台机器 ping 不通本机 WSL，或 telnet/ssh 某个端口连不上。
- `.wslconfig` 里有 `networkingMode=Mirrored`（或怀疑是）。
- 已确认服务在 WSL 里监听 `0.0.0.0`，却从外面进不来。

WSL 使用 `networkingMode=Mirrored` 时，eth 网卡直接拿到宿主机 LAN IP，
**不需要 netsh portproxy**；入站由 Windows 防火墙 + Hyper-V 防火墙共同把关，
Hyper-V 默认 `DefaultInboundAction=Block`。

## 快速判定

```bash
ip -4 addr show | grep inet          # WSL 拿到 LAN IP，且与 Windows 相同 → mirrored
cat /mnt/c/Users/*/.wslconfig        # 确认 networkingMode=Mirrored
ss -tlnp | grep <port>               # 确认监听 0.0.0.0
```

判据：**Windows 本机 `Test-NetConnection <LAN IP> -Port <port>` 失败 ⇒
几乎一定是 Hyper-V 防火墙**，与 WSL 内部 iptables/ufw 无关（WSL 里通常没启用）。

## 修复（需管理员，UAC）

以下示例开放 TCP 2222 和 ICMPv4 echo；把 `$port` 换成实际端口：

```powershell
$port = 2222
$vm = '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}'   # WSL 固定 VMCreatorId
# 1) Hyper-V 防火墙：真正决定 WSL 入站
New-NetFirewallHyperVRule -Name "WSL-Inbound-TCP-$port" -DisplayName "WSL inbound TCP $port" `
  -Direction Inbound -VMCreatorId $vm -Protocol TCP -LocalPorts $port -Action Allow
# 2) Windows 防火墙（AllowHostPolicyMerge=True 时同样生效）
New-NetFirewallRule -Name "WSL-SSHD-$port-In" -DisplayName "WSL sshd $port inbound" `
  -Direction Inbound -Action Allow -Protocol TCP -LocalPort $port -Profile Private,Domain
# 3) ping：Windows 默认没有 ICMPv4 echo 入站规则
New-NetFirewallRule -Name 'WSL-ICMPv4-Echo-In' -DisplayName 'WSL inbound ICMPv4 echo' `
  -Direction Inbound -Action Allow -Protocol ICMPv4 -IcmpType 8 -Profile Private,Domain
```

提权方式（非交互跑）：

```bash
powershell.exe -NoProfile -Command "Start-Process powershell -Verb RunAs -Wait -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','C:\path\fix.ps1'"
```

脚本结果写文件后用 `read_file` 从 `/mnt/c/...` 读回（PS 重定向是 UTF-16LE，read_file 自动转码）。

## 坑

- `Get-NetFirewallHyperVRule` 不支持 `Get-NetFirewallHyperVPortFilter`；端口直接从 `$rule.LocalPorts` 读。
- Hyper-V 规则不支持 `-IcmpTypes` 参数；ping 靠普通防火墙规则 3（Windows 自己应答 echo）。
- 宿主机用自己的 LAN IP 访问在 mirrored 下会走本机回环，早期可能表现为不通，**不能作为唯一判据**；以对端实测 + 服务端日志为准。
- 丢包日志路径 `C:\Windows\System32\LogFiles\Firewall\pfirewall.log`（需 `Set-NetFirewallProfile -LogBlocked True`）。日志 0 条记录 = 包没被拦，问题在更上游（如 AP isolation 或网络分段）。
- 排障完记得 `-LogBlocked False` 关掉，避免留诊断残留。

## 验证

服务端日志比连通性测试更可信：

```bash
journalctl -u ssh -n 30 --no-pager | grep -E 'Accepted|Connection'
ss -tnp | grep ':2222'     # mirrored 下远端连接会显示为 127.0.0.1:<port> ESTAB
```
