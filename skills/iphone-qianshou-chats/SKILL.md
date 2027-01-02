---
name: iphone-qianshou-chats
description: 抓iPhone牵手对话列表，或检查iPhone USB/配对/WDA连通性时用。
version: 1.1.0
---

# 抓取牵手 APP 对话列表

前置：iPhone-use MCP 已注册（Hermes config.yaml `mcp_servers.iphone_use`，command `python3` + args 指向 `~/Public/Projects/iPhone-use/server/iphone_use.py`，`env.DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer`；注册与排障见下节）。WDA 就绪检查：`pua_setup action=status`，未启动则 `pua_setup action=start`（需手机解锁亮屏、USB 连接）。

## 连通性检查（三层：USB → 配对 → WDA；用户说"检查iPhone连通性"直接按此跑）

0. **MCP 在不在**：`hermes mcp list` 应有 iphone_use。只有 context7 = MCP 掉注册了（tools 里搜不到 pua_* 就是这症状），要先把 `mcp_servers.iphone_use` 加回 ~/.hermes/config.yaml；这与 USB/配对是两回事，分开报。
1. **USB 枚举**：`idevice_id -l` 有 UDID（应与 `~/.local/share/iphone-use/config.json` 的 `udid` 一致）→ 物理链路 OK；空=线/口/没插好。辅助：`ioreg -p IOUSB -l -w 0 | grep -i 'USB Product Name'`。工具用 homebrew 的 libimobiledevice（idevice_id/idevicepair/iproxy），`xcrun devicectl` 本机没有不用找。
2. **配对（lockdownd 信任）**：`ideviceinfo` 报 `Could not connect to lockdownd: Invalid HostID (-21)` 或 `idevicepair validate` 报 `Device <UDID> is not paired with this host` → 信任关系失效（不是 USB 问题）。`idevicepair pair` 报 `because a passcode is set. Please enter the passcode on the device and retry` → **手机锁屏**，必须让用户解锁并在手机上点「信任」+输锁屏密码，再重跑 `idevicepair pair`；这层没通时后续全失败，别接着猜。配对记录 `/var/db/lockdown/<UDID>.plist` 用户态读不了，只能 `ls -la`/`stat` 看 mtime 判新旧。
3. **WDA / iproxy**：`iproxy <local_port> <device_port>`（端口看 config.json，常规 18100→8100）→ `curl -m 5 http://127.0.0.1:18100/status` 有 JSON 才算通。**iproxy 报 `Error connecting to device: Connection refused` 基本都是第 2 层配对失效的连带结果，先修配对**。Wi-Fi 旁路：扫局域网 `192.168.1.0/24` 的 8100(WDA)/62078(iOS Wi-Fi 同步)；`idevice_id -n` 有输出才说明做过 Wi-Fi 同步配对，62078 开但无配对记录一样走不通。

## 步骤

1. **就绪检查**：`pua_ready` → `ready:true` 才继续。`phone_locked` 错误 → 提醒用户解锁（已设置永不自动锁屏，一般不会锁）。
2. **找 APP**：`pua_apps {query:"牵手", source:"installed"}` → bundle_id `com.yaymedialabs.love`。
3. **启动**：`pua_launch_app {bundle_id:"com.yaymedialabs.love"}`。
4. **切到消息 tab**：`pua_observe` 拿节点树，找 TabBar 里 label="消息" 的 Button，点其中心坐标（实测 [263, 793]，若改版以观察值为准）。
5. **采集对话 Cell**：消息页 Cell 结构 = 顶部 StaticText(名字, y+23) + 下方 StaticText(预览, y+46)。用 pua_observe 收集 type=Cell 及其区域内的 StaticText；`pua_swipe direction:up` 滚动一屏重复采集，按 (name, preview前20字) 去重。列表约 4 页，滚 5-6 次采全。
6. 分组标题（"等你回复 (N)"、"其它消息"）是 Section 头，不在 Cell 里，按 y 顺序归属。

## Hermes 端安装与排障（2027-01 实测）

- 技能来源：`~/Public/Projects/iPhone-use`（github.com/zhongerxin/iPhone-use，v0.3.16），上游 `skills/iphone-use`、`skills/iphone-use-setup` 已复制到 `~/.hermes/skills/devops/`。
- MCP 注册（交互问 Enable all 20 tools 时要喂 `y`）：
  `printf 'y\n' | hermes mcp add iphone_use --command python3 --args /Users/fanzuquan/Public/Projects/iPhone-use/server/iphone_use.py`
  再设 `hermes config set mcp_servers.iphone_use.env.DEVELOPER_DIR /Applications/Xcode.app/Contents/Developer`
- 当前会话没加载 pua_* 工具时，用本技能自带脚本直接走 stdio JSON-RPC 调服务：`python3 ~/.hermes/skills/devops/iphone-qianshou-chats/scripts/mcp_call.py '[["pua_setup",{"action":"status"}]]'`；长任务（build/start/recover）用 `scripts/poll_job.py <job_id> 30` 轮询到终态。别把脚本放 ~/.hermes/cache/scratch 里当长期资产（24h 会清）。
- 校验链（按顺序）：`idevicepair validate`（失败 → 手机解锁后在弹窗点信任，`idevicepair pair`）→ `xcodebuild` 能跑（xcode-select 不能指向 CLT；`sudo xcode-select -s /Applications/Xcode.app/Contents/Developer` 或设 DEVELOPER_DIR）→ 目的地可见（缺 iOS 平台就 `xcodebuild -downloadPlatform iOS`，约几分钟）→ WDA 签名有效（`No Accounts`/`provisioning profile has expired` 需用户在 Xcode → Settings → Accounts 重新登录 Apple ID，Team 2N697H3F5J，助手不得代输凭据）→ build 成功后 start；若报 `Developer App Certificate is not trusted`，需用户在 **iPhone 设置 → 通用 → VPN与设备管理** 里点开发者证书 → 信任 → 输锁屏密码 → 再 start → `pua_ready` 返回 ready=true（proof 各字段 true）即通。
- `xcodebuild -downloadPlatform iOS` 必须加 `-verbose` 且前台跑：不加时全程无输出像卡死，后台静默也判不了死活；加后可见 `Downloading iOS 26.x Simulator... Done.`，几分钟装完。报错里的 “iOS 26.2 is not installed” 指 Xcode 自带平台包版本，不是手机系统版本（手机 27.3.1 装完平台后仍是可用目的地）。
- WDA 就绪判据：`curl -s http://127.0.0.1:18100/status` 返回 JSON（18100 由 iproxy 或 pua_setup start 自带转发）。
- 本机曾遇 `open /Applications/Xcode.app` 报 -10664、LaunchServices 查不到 Xcode：直接跑 `/Applications/Xcode.app/Contents/MacOS/Xcode` 可拉起 GUI。
- iPhone 必须解锁亮屏并保持"信任此电脑"；iPhone Mirroring 占用连接时先退出它。

## 坑

- pua_tap/pua_swipe 返回 verified:false 是正常的（延迟验证），用 pua_observe 确认效果。
- 姓名可能重复（如"可乐"两条），去重键加 preview。
- WDA 签名 7 天过期（免费签名）：`pua_setup action=start` 报到 `provisioning profile has expired`（0xe8008011）时改走 `pua_setup action=build` 重签重装，再 start；build 报 `No Accounts` 就是 Xcode Accounts 的 Apple ID 登录掉了，只能让用户在 Xcode 里自己登录（助手不碰凭据）；证书信任过期时需手机上重新信任（设置→通用→VPN与设备管理）。
- exit code 74（runner 启动即退）= 手机重启可解；"Unlock iPhone to Continue" = 手机锁屏。
- `pua_setup action=status` 的 `jobs` 数组混着历史失败 job（顺序也不严格），别当成当前故障；判当前状态看 `service.ready`/`reachable`，或直接 `pua_ready` 看 `ready:true` + proof 各字段 true。
- build/start 是后台 job：拿到 `job_id` 后按 id 轮询到终态（`scripts/poll_job.py <job_id> 30`），失败先读 `log_tail` 再决定下一步，不要重复 start。
- `pua_ready(screenshot=false)` 时 proof 里 `screenshot_readable:false` 属正常，不代表通道坏。
- WDA 构建需 Xcode 已登录 Apple ID（Accounts 面板），Team ID 用 **2N697H3F5J**（祖权 范 Personal Team，来自 ~/Library/Developer/Xcode/UserData 里 IDEProvisioningTeams 记录），证书 CN 括号里的 ARNHN3RZNS 不是 Team ID。
- 本机 HTTPS 直连 GitHub 不通，git clone WDA 用 SSH（git@github.com:appium/WebDriverAgent.git，checkout d17782422d55ff1e5e0ceb74eb1fd509cc0c35b6 = 16.14.0）。
