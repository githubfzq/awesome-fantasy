---
name: macos-system-extension-approval
version: 1.0.0
author: Hermes Agent
license: MIT
description: macOS 客户端装完卡在系统扩展/网络扩展批准时的排障。
metadata:
  hermes:
    tags: [macos, system-extension, network-extension, vpn, troubleshooting]
    category: apple
    related_skills: [macos-computer-use]
---

# macOS 系统扩展 / 网络扩展批准排障

## When to Use
装了带系统扩展或网络扩展的客户端（零信任 VPN、DNSProxy、防火墙、虚拟网卡等）后不工作；安装向导卡在「隐私和安全性」；系统提示「系统软件已被阻止载入」或「“X” 想添加 DNS Proxy 配置」。也用于远程看屏判断用户卡在哪一步。

## 判定当前状态

```
systemextensionsctl list
```

逐条看 `enabled/active` 与 `[state]`：
- `[activated enabled]` = 已批准生效
- `[activated waiting for user]` = 扩展已装但**等用户批准** → 这就是卡点

输出头部带 teamID / bundleID / 建议的设置路径（network_extension 会提示去「登录项与扩展 → 网络扩展」）。批准前核对 teamID/bundleID 是否对得上客户端，别批准来源不明的扩展。

## 批准入口按 macOS 版本不同

| 系统 | 入口 |
|---|---|
| macOS 15+（含 26/27） | 系统设置 → 通用 → 登录项与扩展 → **网络扩展** → 打开对应 app 的开关（Touch ID/密码） |
| macOS 13/14 | 系统设置 → 隐私与安全性 → 安全性 → 「来自应用程序 X 的系统软件已被阻止载入」→ 允许 → 输密码 |

**第三方安装向导的示意图常是旧版 UI**：新版系统在「隐私与安全性」里找不到「系统软件已被阻止载入」不代表已批准——要去「网络扩展」看开关。

## 后续步骤
1. 打开网络扩展开关后，通常再弹系统对话框「“X” 想添加 DNS Proxy 配置 — 可能会过滤或监测您 Mac 的全部 DNS 活动」→ 允许。
2. 回到安装向导点「检测是否允许」→「下一步」（下一步常是「检测证书设置」：安装并信任根证书到钥匙串）。
3. 验证：`systemextensionsctl list` 状态变 `[activated enabled]`。

## 坑
- 安装向导的引导窗口是客户端 app 自己的窗口，不是网页：演示动画在 app 包资源里（如 `TrustAgentLauncher.app/Contents/Resources/guide_step*.gif`），可用 PIL 抽帧看官方步骤。
- 截图里别把向导插图里的示意弹窗当成真实系统弹窗：真实系统对话框在屏幕居中，示意图只落在向导右侧插图区域内。
- 缺 Accessibility 权限时无法代点（computer_use 返回 `permissions_pending`）：见技能 macos-computer-use，先只读看屏并把点击步骤写给用户。
