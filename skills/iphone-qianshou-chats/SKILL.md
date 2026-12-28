---
name: iphone-qianshou-chats
description: 抓iPhone牵手APP对话列表。用户说"抓牵手/看牵手消息"时用。
version: 1.0.0
---

# 抓取牵手 APP 对话列表

前置：iPhone-use MCP 已注册（Hermes config.yaml `mcp_servers.iphone_use`，python3.10 跑 ~/Public/Projects/iPhone-use/server/iphone_use.py）。WDA 就绪检查：`pua_setup action=status`，未启动则 `pua_setup action=start`（需手机解锁亮屏、USB 连接）。

## 步骤

1. **就绪检查**：`pua_ready` → `ready:true` 才继续。`phone_locked` 错误 → 提醒用户解锁（已设置永不自动锁屏，一般不会锁）。
2. **找 APP**：`pua_apps {query:"牵手", source:"installed"}` → bundle_id `com.yaymedialabs.love`。
3. **启动**：`pua_launch_app {bundle_id:"com.yaymedialabs.love"}`。
4. **切到消息 tab**：`pua_observe` 拿节点树，找 TabBar 里 label="消息" 的 Button，点其中心坐标（实测 [263, 793]，若改版以观察值为准）。
5. **采集对话 Cell**：消息页 Cell 结构 = 顶部 StaticText(名字, y+23) + 下方 StaticText(预览, y+46)。用 pua_observe 收集 type=Cell 及其区域内的 StaticText；`pua_swipe direction:up` 滚动一屏重复采集，按 (name, preview前20字) 去重。列表约 4 页，滚 5-6 次采全。
6. 分组标题（"等你回复 (N)"、"其它消息"）是 Section 头，不在 Cell 里，按 y 顺序归属。

## 坑

- pua_tap/pua_swipe 返回 verified:false 是正常的（延迟验证），用 pua_observe 确认效果。
- 姓名可能重复（如"可乐"两条），去重键加 preview。
- WDA 服务 7 天过期（免费签名）：过期后重新 `pua_setup action=start` 会自动重签；证书信任过期时需手机上重新信任（设置→通用→VPN与设备管理）。
- exit code 74（runner 启动即退）= 手机重启可解；"Unlock iPhone to Continue" = 手机锁屏。
- iPhone Mirroring 占用连接时先退出它。
- WDA 构建需 Xcode 已登录 Apple ID（Accounts 面板），Team ID 用 **2N697H3F5J**（祖权 范 Personal Team，来自 ~/Library/Developer/Xcode/UserData 里 IDEProvisioningTeams 记录），证书 CN 括号里的 ARNHN3RZNS 不是 Team ID。
- 本机 HTTPS 直连 GitHub 不通，git clone WDA 用 SSH（git@github.com:appium/WebDriverAgent.git，checkout d17782422d55ff1e5e0ceb74eb1fd509cc0c35b6 = 16.14.0）。
