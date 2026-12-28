---
name: homebrew-troubleshooting
description: Homebrew 安装失败或 CLT/Xcode 工具链报错时使用。
agent_created: true
---

# Homebrew 安装与工具链排障（macOS）

## 步骤 1：先读完整报错尾部，定位真正卡住的阶段

brew 一次运行可能同时输出多段问题（CLT/Xcode 版本警告或 Error、preamble 的 tap trust 警告、最后的下载失败）。**顺序从上往下看会误判**——先用 `herdr pane read` 或完整输出确认最后一个 `Error:` 在哪一阶段：Fetching/Download（网络）→ Installing（文件冲突）→ 工具链检查（CLT/Xcode）。tap trust 警告一般与 core cask/formula 安装无关，不要顺手 trust/untap 用户的一堆第三方 tap。

涉及 `/Library/Developer` 系统目录和 `xcode-select` 切换的操作需要管理员权限：在目标终端/pane 里由用户输密码的方式执行（流程见技能 `herdr-pane-ops` 的密码/GUI 交互节）。

## 步骤 2：按具体失败类型处理

### A. 下载失败 `curl: (28) Failed to connect to github.com port 443`

典型原因：执行环境（如 herdr pane、后台 shell）没有代理环境变量，而本机直连 GitHub 不通、走本地代理通。

1. 先验证本地代理能正常拉到 GitHub release 链接（带 `-x` 指定代理发一个 `curl -sI` 请求，返回 302 即正常）；端口号先确认在监听（本机常用 `7899`），不要盲信固定端口。
2. 在**执行 brew 的那个 shell / pane**里 export `https_proxy`、`http_proxy`、`ALL_PROXY` 指向该本地代理后重跑 brew。只在 agent 自己的 terminal 工具子进程 export 不会传给已在运行的目标 pane shell；export 在目标 pane 内会对后续命令持续生效。
3. `softwareupdate` / CLT 系统下载走系统通道，不依赖上述 export。

### B. Cask 报 `It seems there is already a Font/Binary at '<path>'`

机制：`~/Library/Fonts/` 或 `/usr/local/bin` 下有以前手动安装的文件，不归 brew 管理，默认拒绝覆盖。

1. `ls -la` 核对同名文件列表与日期；不要直接删除了事。
2. 先备份到 `~/.hermes/cache/scratch/<名称>-backup/`（`cp -p` 保留属性），再执行 `brew install --cask --force <cask>` 覆盖并纳入 brew 管理。
3. 验证：`brew list --cask --versions <cask>` 有版本号，且文件大小/mtime 更新为新版本（`--force` 过程中出现 `Warning: ... overwriting` 属正常）。

### C. `Your Command Line Tools (CLT) does not support macOS <版本>` / CLT 目录损坏

先查四样东西再决定路径：
```bash
xcode-select -p                          # 指向 Xcode.app 还是 CommandLineTools
pkgutil --pkg-info=com.apple.pkg.CLTools_Executables   # CLT 是否有安装收据及版本
ls /Library/Developer/CommandLineTools/SDKs/
softwareupdate --list                    # 有时只列 macOS 更新、不列 CLT 更新，不能据此断定没有 CLT 更新
```

当 CLT 目录存在但**没有 CLTools 包收据、工具链残缺**（或升级 macOS 后被判定不受支持）时，按 Homebrew 官方建议重置重装（以下命令需管理员权限，由用户在 pane 里输密码执行）：
1. 把损坏的旧目录**可逆地搬走而不是直接删除**：用 `mv` 将 `/Library/Developer/CommandLineTools` 移到 `/tmp/CommandLineTools.bak`（新装验证通过后再清理备份）。
2. 运行 `xcode-select --install`，让系统安装器重新安装匹配当前 macOS 的 CLT。
- 过程会弹出独立的「Install Command Line Developer Tools」GUI 窗口，需用户点「安装」并同意许可协议；用 `/Library/Updates/<id>` 目录体积增长看下载、`pkgutil --pkg-info` 看安装版本。

**验证与收尾（关键，别只看 pkgutil）：**
- **CLT 不含 `usr/bin/xcodebuild`**（xcodebuild 只属于 Xcode.app）——不要拿它当 CLT 是否装好的判据；看 `pkgutil` 版本号、`SDKs/MacOSX<ver>.sdk` 软链，以及用 clang 实编译测试程序。
- 检查 `xcode-select -p`：如果仍指向**旧版 Xcode.app**，默认 `cc` 会用旧 Xcode 的 `ld` 去链新 SDK 的 `libSystem.tbd`，报 `ld: tapi error: malformed file ... unknown architecture`——CLT 本身没坏，是链接器版本太旧。
- 修法（不做 iOS 工程、只为 brew/命令行编译时最省事）：用 `xcode-select --switch /Library/Developer/CommandLineTools`（需管理员权限）切到 CLT，保留 Xcode.app 不删（以后可 App Store 升级 Xcode）。
- 编译测试注意给**整条编译命令**设置 `DEVELOPER_DIR`（或 export 后跑），只在前一条 `--version` 上临时赋值会导致编译仍用旧路径，得出假阴性。

## 最终验收清单

- [ ] `xcode-select -p` 指向预期工具链（无 Xcode 需求时应为 `/Library/Developer/CommandLineTools`）
- [ ] 默认 `cc` 编译一个 `int main(){return 0;}` 并运行成功
- [ ] `brew config` 显示 CLT 为新版本，`brew doctor` 无 CLT / Xcode 相关 Error 或 Warning（其他历史 Caskroom/dylib 警告单独说明、不混为本次问题）
