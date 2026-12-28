---
name: reverse-proxy-egress
description: Troubleshoot SSH reverse-forward proxy egress chains.
version: 1.1.0
author: Hermes Agent
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [ssh, proxy, socks5, remote-forward, egress, troubleshooting]
---

# 受限出口服务器的反向代理链路（microsocks + SSH RemoteForward + gost）

## 拓扑

```text
本地 microsocks（SOCKS5，例如 0.0.0.0:<LOCAL_SOCKS_PORT>）
  ↑ SSH RemoteForward <REMOTE_SOCKS_PORT> localhost:<LOCAL_SOCKS_PORT>
    （由 ~/.ssh/config 的 Host 条目携带）
远程受限服务器 gost -L http://:<REMOTE_HTTP_PORT> \
  -F socks5://<PROXY_USER>:<PROXY_PASSWORD>@localhost:<REMOTE_SOCKS_PORT>
  ↓
受限服务器上的 curl/pip/apt 走 http://localhost:<REMOTE_HTTP_PORT>
```

部署拓扑和端口通常由使用者预先确定；不要擅自改动或替换组件。

## 启动顺序

进程可以由使用者手动管理，也可以用服务管理器托管；关键是按以下顺序启动：

1. 本地：`microsocks -p <LOCAL_SOCKS_PORT> -u <PROXY_USER> -P <PROXY_PASSWORD>`
2. 隧道：`ssh -N <受限服务器>`，并确认 `~/.ssh/config` 中的 `RemoteForward`
   已生效；或使用会建立同样转发的连接工具。
3. 远程：`gost -L http://:<REMOTE_HTTP_PORT> -F socks5://<PROXY_USER>:<PROXY_PASSWORD>@localhost:<REMOTE_SOCKS_PORT>`
4. 使用：`export http_proxy=http://localhost:<REMOTE_HTTP_PORT> https_proxy=http://localhost:<REMOTE_HTTP_PORT>`

密码优先从环境变量、配置文件或 SSH 配置读取，不要写进命令历史或日志。

## 逐跳诊断（链路不通时按此顺序定位）

隧道生命周期 = 那条 SSH 进程。远端 gost 日志里出现
`connection reset by peer` 指向 `127.0.0.1:<REMOTE_SOCKS_PORT>`，
通常表示隧道断了，不是 gost 本身的问题。

1. **本地 microsocks 活着吗**：`ss -tlnp | grep <LOCAL_SOCKS_PORT>`；
   直连做 SOCKS5 握手（错密码应回 `0101` 认证失败 = 代理本身正常）。
2. **隧道通吗**：从远端 `socket.create_connection(("127.0.0.1", <REMOTE_SOCKS_PORT>))`
   —— 超时 = 转发没建；`ConnectionRefusedError` = 端口空着（隧道已断）。
3. **gost 通吗**：远端 `curl --proxy http://localhost:<REMOTE_HTTP_PORT> -I https://example.com`
   返回 200 = 全链路通。

## 坑

- **RemoteForward 只在对应 SSH 会话存活时存在**。ControlMaster mux、
  终端复用器或远程管理工具持有的连接也算；杀掉 mux 后某些工具会自动重连并
  重绑端口。若要让端口真正释放，先停掉对应管理会话，再清理残留 mux。
- 本地临时补隧道验证时加 `-o ClearAllForwardings=yes`，避免 ssh_config 里
  其它 RemoteForward 与已有会话冲突；验证完杀掉，别留孤儿进程。
- 密码不要写进命令历史或日志；gost 命令行参数可能暴露在进程列表或终端标题里，
  更稳妥的做法是使用 gost 配置文件或受限权限的环境变量。
