---
name: chrome-bookmark-ops
description: Use when 查/列/校验/清理 Chrome 书签，含判 URL 被墙还是真死。
version: 1.0.0
author: reese
license: MIT
metadata:
  hermes:
    tags: [chrome, bookmarks, link-check, gfw]
    related_skills: [blocked-page-recovery]
---

# Chrome 书签操作（macOS）

## When to Use

用户提到 Chrome 书签时使用：列出某个分组/全部书签、批量检查书签 URL 是否失效（区分「本地被墙」vs「域名真死」vs「换新域名」）、清理或更新书签。也适用于任何需要在本机（中国大陆网络）判断一个境外域名死活的场景。

## 读书签树：唯一可靠路径是 AppleScript

1. 不要走文件路径：`~/Library/Application Support/Google/Chrome/*/Bookmarks` 的 JSON 被 TCC 挡住（`Operation not permitted`）。该目录用 search_files(target='files') 有时能部分看到、Chromium/Chrome for Testing 下只有 Crashpad，这些都读不到书签——直接放弃文件路径，不要在这里耗时间。
2. 用 AppleScript 让运行中的 Chrome 自己报书签（Chrome 有权限读自己的书签）：
   - 把脚本写到 `/tmp/*.scpt` 再 `osascript /tmp/x.scpt` 执行。inline `osascript -e '...'` 在中文 locale 下即使英文术语语法正确也报「预期是行的结尾/预期是类名称」等解析错误——是本地化解析问题，不是脚本写错，别试图改成中文术语（`书签文件夹` 同样报错）。
   - 用 heredoc/脚本文件跑 osascript 在 Hermes 终端会触发用户审批，属预期，等批准即可。
3. 术语以 Chrome 的 scripting.sdef 为准（英文术语有效；不确定就 `grep bookmark "/Applications/Google Chrome.app/Contents/Resources/scripting.sdef"`）：
   - 顶层：`bookmark folders of bookmarks bar`、`bookmark items of bookmarks bar`；还有 `other bookmarks`。
   - 文件夹内：`bookmark folders of f`（子文件夹）、`bookmark items of f`（书签）。
   - 属性：文件夹用 `name`，书签用 `title` 和 `URL`；`title of b`（不是 name）。
4. 递归两层（组 → 子组 → 书签）即可覆盖大多数用户的结构；先列顶层文件夹名确认分组，再按用户指名的组下钻。

### 多个 Chrome 实例时，AppleScript 只会连上其中一个

`tell application "Google Chrome"` 绑定的是单个实例。若同时跑着一个带独立 `--user-data-dir` 的临时/自动化 Chrome（例如 OA 脚本用的 `/tmp/oa-chrome-profile` + `--remote-debugging-port=9222`），书签会从那个实例读出来，典型表现是 bookmarks bar / other bookmarks 都是 0 条，而主 Chrome 其实书签很多。

1. 先认实例：`ps -axo pid,command | grep "Google Chrome.app/Contents/MacOS/Google Chrome" | grep -v grep` 看有没有带 `--user-data-dir=` 的第二个进程；`curl -s http://127.0.0.1:9222/json` 可看临时实例开的标签页。
2. 只读手段都穿不过去：Chrome 数据目录受 per-app 数据保护，`cp` 和 `Finder duplicate` 都报 `Operation not permitted` / `sandbox_extension_issue_file failed` —— 别再试文件路径或 Finder 拷贝。
3. 让临时实例让路（会短暂关掉它，属可接受）：先确认空闲（`lsof -nP -iTCP:9222` 只有 LISTEN、无 ESTABLISHED；CPU≈0），再 `kill <它的 pid>`（不要 `osascript ... quit`，可能把主 Chrome 一起带走），随后 AppleScript 会落到主 Chrome 上。
4. 事后恢复临时实例用 `open -na "Google Chrome" --args --user-data-dir=<dir> --remote-debugging-port=9222 ... <url>`：它经 LaunchServices 在 GUI 会话里启动、能常驻；直接从终端后台起（`&`/nohup 或工具 background=true）会立即退出。若启动即退，先删 profile 目录里残留的 `SingletonLock/SingletonSocket/SingletonCookie` 再起。

## 校验书签 URL 是否失效：先判死，再判被墙

本机直连超时 ≠ 站死了。判定流程与判定表见 `references/china-link-liveness.md`：本地 curl → Cloudflare DoH 判域名死活 → 海外抓取二次确认 → 评测站交叉核实找新地址。

## 更新书签：直接改属性（AppleScript 可写）

`bookmark item` 的 `URL` 和 `title`、`bookmark folder` 的 `title` 在 scripting.sdef 里没有 `access="r"` 标记，是可写的：`set URL of b to "https://..."` / `set title of b to "..."` 直接生效，不用碰被 TCC 挡住的 Bookmarks JSON，也不用 UI 自动化。
- 按 URL 子串定位旧条目（`if (URL of b) contains "old.domain"`），改 URL 时把标题里带旧域名的也一并改掉。
- 改完立刻用列书签脚本回读复验。
- 变量别叫 `log`（AppleScript 保留字），`set log to ...` 报 -10006；用 `outp` 之类。
- 顶层 `make new tab` 在 `tell application "Google Chrome"` 下报 -10024，必须 `tell window 1` 里 `make new tab with properties {URL:"..."}`。

## 删除书签：chrome://bookmarks 页里调 chrome.bookmarks API

AppleScript 字典没有 delete 命令，但 chrome://bookmarks 页面的 JS 上下文里有 `chrome.bookmarks`（getTree / remove / search），可以精确按 URL 删：

1. 确保有 chrome://bookmarks 标签页并设为 active tab（`tell window 1 to make new tab with properties {URL:"chrome://bookmarks"}`）。
2. `execute t javascript "<JS>"` 跑：`chrome.bookmarks.getTree(function(tree){ ... walk 收集 URL 命中项 ... 逐条 chrome.bookmarks.remove(id, cb) })`，结果写进 `window.__log`。
3. JS 是异步的：execute 立刻返回（拿不到结果）。`delay 2`–`3` 后再 `execute t javascript "window.__log"` 读回。
4. 命中项先按 id 去重再 remove（同一 id 二次 remove 只会在 lastError 报错，无害但污染日志）。
5. 删除后 Chrome 重载书签模型，紧接着用 AppleScript 回读可能瞬时返回 0 个顶层文件夹——等 1–2 秒重试即可恢复，不是误删，别慌。
6. 若 `execute javascript` 报 error 12（「通过 AppleScript 执行 JavaScript 的功能已关闭」），到 查看 → 开发者 → 允许 Apple 事件中的 JavaScript 重新勾上（Chrome 重启后可能自行关闭）。
7. 长脚本写文件再用 `(read POSIX file "/path/x.js") as «class utf8»` 读入传给 `execute t javascript`，避免引号转义地狱；scratch 目录 `~/.hermes/cache/scratch/` 可写。

## 全量导出后检索

要回答「某组里哪些条目与 X 相关」这类问题时，别一条条读：先用一个 AppleScript 脚本把书签树按 `### 组` / `## 组/子组` 前缀逐行导出（每行 `title | URL`）到 scratch 文件，再 grep/解析。反过来，对每个条目单独下钻查询会重复几十次请求。

**osascript 每次调用都要用户授权审批，用户明确要求能少用就少用**：把本次需要的读取合并进同一个 `.scpt`（一次把顶层 + 子组 + 子子组全导到 scratch 文件再读文件），别为每个分组各跑一次；先列顶层再按名下钻是两次调用，能一次全导就一次。能走 HTTP API / curl / ssh 的事（Jenkins、GitLab 查询等）一律不要用 AppleScript。

## 敏感信息

书签 URL 里可能带凭据（`?token=...`、带 password 参数的登录链接）。汇报时只说「该条目 URL 内嵌 token，建议去掉」，**不要把 token 原文抄进回答**；被问到也不要复述。

## 组内条目可能是内部系统入口

书签里的公司内部域名（Jenkins、GitLab、Harbor 等）常是内网地址，本机直连超时或 403 并不代表系统失效。判定「系统是否在用/是否产镜像」要走对应的 API 下钻，而不是按书签标题猜测——见技能 `internal-cicd-build-map`（CI/CD 与镜像构建链路盘点）。

## 动手前先确认

先把「清理清单」（删哪些、改成什么、依据）按下面的汇报格式报给用户确认，确认后再改/删；改完、删完都回读书签树复验并回报剩余条数。

## 汇报格式（用户偏好）

- 用三档表格汇报：✅ 可用 / ⚠️ 失效但有新地址（附新地址和依据）/ ❌ 失效建议清理；每行给出判定依据（DNS 状态码、HTTP 码、来源），不要只写「打不开」。
- 用户是技术用户，直接给结论表，不铺陈排查过程。
- 判定为「被墙（DNS 污染）」的条目按保留处理，只标注「国内需代理可达」；不提供代理验证、代理方案或翻墙工具配置。
