---
name: postman-local-inspection
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [postman, macos, inspection, cdp]
    related_skills: [network-topology]
description: Use when inspecting/editing local Postman on macOS via CDP.
---

## When to Use
查/改本机 Postman：登录态、collections/environments、批量替换请求 URL 变量、跨机数据迁移。桌面自动化（点击/AX）对 Postman 无效，一律走 CDP。
查本机 Postman 的登录状态、collections/environments、或做跨机 Postman 数据对比迁移时使用。桌面自动化（点击/AX）对 Postman 无效，一律走 CDP。

# Postman 本地检查（macOS）

## 登录态（纯文件，不开 UI）
- `~/Library/Application Support/Postman/storage/userPartitionData.json`：`users{}` 为空=未登录；登录后含 userId/email/teamId/region 和 meta.lastUpdated。账号身份以此为准。
- 多机器同账号时云端 collection 集合一致，差异只在本地层——离线快照对比见 references/offline-snapshot-diff.md。

## 读取 UI 数据：直接走 CDP
- 桌面自动化对 Postman 无效（CGEvent 点击无反应、AX 树恒空——Electron 不激活、cua-driver 的 page 工具因无调试端口挂起）；不要在这三条路上耗时间。
1. `kill -TERM <pid>` 优雅退出 → `open -a Postman --args --remote-debugging-port=9222`
2. 新版 Electron 可能忽略该端口：实际端口读 `~/Library/Application Support/Postman/DevToolsActivePort`（首行数字）
3. `curl 127.0.0.1:<port>/json` 取 page target 的 webSocketDebuggerUrl；Python(aiohttp/websockets) 发 `Runtime.evaluate`（returnByValue）
4. 读全文用 `document.body.innerText`；点击必须对 `[data-testid="sidebar-row-name"]`（按 textContent.trim() 匹配）发完整事件序列 pointerdown→mousedown→pointerup→mouseup→click，只 `.click()` 常不触发
5. Workspaces 全列表：顶部 Workspaces → View all workspaces → 表格 TR 行
6. Collection 请求树：点 collection 行展开；侧栏虚拟渲染、展开后行索引漂移——每次按名字重新枚举，勿缓存索引；请求 URL 在 innerText 的 `Save\nShare\n<URL>\nSend` 段；FastAPI 导入的集合带 Successful Response/Validation Error 占位请求，可据此判断导入来源
7. Environments：点请求页右上角 "No Environment" 下拉里的环境名即 pin 并在侧栏展开 ENVIRONMENTS 区；UI 里变量值常为空，真实主机值在离线快照/请求历史里
- 副作用：重启会触发自动更新；用完无参重启去掉调试端口。

## 写入：回填环境变量值（已验证路径）
驱动器：`scripts/fill_env_values.py`（Python + aiohttp 走 CDP）。先 backup `storage/userPartitionData.json`，再逐条规则：
- **值单元格是 Draft.js 富文本**：点击后 `document.activeElement` 是 `public-DraftEditor-content`。替换文本一律用 `document.execCommand('selectAll')` + `document.execCommand('insertText', new)`（focus 在编辑器内时 execCommand 只作用于该编辑器）。**不要用 Cmd+A**（键盘全选会选到整页，旧值被追加 N 份）；**也不要用 DOM `Range.selectNodeContents`**——Draft.js 不认 DOM 选区，选区失效时 insertText 会把新文本**追加**到旧值后面而不是替换，批量脚本里就是这种静默追加污染了一整批请求 URL
- **列名是 `sessionValue`**（表头显示 "Value"），选择器 `td[data-column-id="sessionValue"]`，不是 `value`
- **切环境要点侧栏**：点侧栏 ENVIRONMENTS 区（先展开 `data-testid=sidebar-panel-environment`）里的环境名，会新开该环境的工作台 tab，右侧变量表随之切换。请求页右上角 `env-filter-select-trigger` 下拉只改“当前请求用的环境”，**不会**切换右侧变量表——只动下拉会把所有环境的值写进同一张表
- **反向也成立：开环境 tab ≠ 请求会用这个环境**。请求发送时解析变量用的是请求页右上角 `env-filter-select-trigger` 选中的那个环境（`Environment <name>`）。新建/改完某环境的变量后直接点 Send，若下拉还停在旧环境（如 feiliks），会报 `{{var}} 未定义` 或 URL 非法。判据：读 `[data-testid*="env-filter-select"]` 的 textContent；修复：点它 → 点 `[role=option]` 里目标环境名（或直接发请求前确认下拉文本）。
- **新建环境**：侧栏 `sidebar-create-new-button`（要发 pointerdown→…→click 序列）→ 菜单项 `Environment` → 新 env 会开 tab（名字是 `New Environment`）→ 改 `input[data-testid="aether-breadcrumb-rename-input"]`（用 nativeInputValueSetter + input 事件，再发 Enter keydown）；变量行用表格底部 `Add variable` 单元格：点击后直接 `Input.insertText` 写 key → Tab → 写 value → Tab
- **回读校验必须对齐环境**：写完回读同一行 `.editable-cell` 文本比对，同时确认 breadcrumb（`environment-workbench-header-breadcrumb-item__label`）里当前环境是目标环境，否则会把 A 环境的成功误报成 B 环境的成功
- 侧栏环境行是虚拟渲染，同一时刻只有部分环境在 DOM 里；找不到就先展开 ENVIRONMENTS 区再枚举
- 写值前先备份本机 `storage/userPartitionData.json`，避免误改后难以回退

### 新建 collection / item / 环境（已验证）

- **collection 和请求能走云端 API 就用 API**：`POST /v3/collections/?workspace=<ws>`（body 只放 `{name, variables:[…]}`，带 `items` 会 400）建集合；`POST /v3/collections/<collId>/items/` 逐条建请求（201）。建完本机 UI 要 `Page.reload` 才显示新集合
- **环境没有云端 API**（`service` 试 `env/environment/environments/workspace` 全 `invalidServiceError`）→ 新建环境、加变量、改名只能走 UI
- 加变量：点表尾 `Add variable` 的 `.editable-cell` → `Input.insertText` 变量名 → `Tab`（焦点自动进同一行 value 单元格）→ `Input.insertText` 值 → `Tab`；空值（占位 api key）直接 Tab 过
- 新建环境：对 `[data-testid="sidebar-create-new-button"]` 必须发 pointerdown→…→click 全序列才弹菜单（裸 `.click()` 不弹）→ 点菜单里的 `Environment`（同名节点取最后一个）→ 改名用 `input[data-testid="aether-breadcrumb-rename-input"]`（原生 value setter + input 事件 + Enter）；`document.title` 会滞后，以 breadcrumb 文本为准
- **IDB 的 `values[].value` 是初始值，UI 编辑的是当前值（`sessionValue`）**：写完 IDB 回读仍是空串，不能用它校验；校验 = `Page.reload` 后在 UI 表里读
- 打印含双花括号变量的字符串会被安全层打码，校验写入值用布尔/长度断言（startswith / len），别打印原文
- 端点与 body 完整示例见 references/postman-cloud-api.md §11

## 批量改请求 URL / 变量占位符：先走云端 API，别走 GUI

**能用 Postman 自己的云端 API 改的，就不要在 GUI 里逐行改。** GUI 路径有硬上限：每个 `Successful Response` / `Validation Error` 节点各有自己的 url 字段，GUI 点不到；点开它们是父请求的 workbench，于是同一个父请求被反复编辑——这正是批量脚本把 URL 污染成 `newurl+尾巴` 的根因。完整端点、鉴权、JSON Patch 格式、IDB 快照结构见 references/postman-cloud-api.md。

**已实战跑通**：7 个 collection / 476 个 item（150 请求 + 326 示例），识别 234 个待改 → 批量 PATCH 115 处 → 全量回读 476/476 通过、残留 0。现成脚本：`scripts/batch_fix_cloud.py`（改）、`scripts/verify_cloud_urls.py`（校验）。

要点：
- 公开 API（api.postman.com）用不了——`access_token` 不是 API Key，会 401
- 传输层是 bifrost 网关 `POST /ws/proxy`，body `{service,method,path,body}`；写端点是 **PATCH** + JSON Patch `[{op:'replace',path:'/url',value:...}]`
- 端点格式**从 app bundle 里 grep**（`requester-desktop-*.min.js` 里搜 `v3/collections`）——比试错快一个数量级
- 本地 IndexedDB（`…-v3-collections` 库）是**权威快照**，用来一次遍历盘出全部 item（含 example）与集合归属；但**直接改它无效**，reload 会被云端同步覆盖
- `{{baseUrl}}` 是**集合级变量**（collection 的 `variables` 数组），不是环境变量；改请求 url 后该变量就没人引用了，建议在 UI 里手工删掉（collection 级变量的 PATCH 格式未知，`PATCH /v3/collections/<id>` 会报 `invalid data in request body`）
- 改完每条立刻 GET 回读校验，别信写请求自己的返回；**476 个 item 串行拉取会超时**，校验必须并发（12 worker）
- **“UI 已改”≠“已持久化”**：UI 改动不会立刻上云（实测云端 GET 仍是旧值），反之改完云端本机 UI 需刷新才显示新值。**以云端回读为唯一真相**
- 审计判据要同时查格式与归属：格式干净但**变量用错集合**（如 file parser API 的请求带 `{{idp2BaseUrl}}`）纯正则抓不到
- 污染 URL 还原：追加型污染在**第二个 `{{` 处**截断即原 URL；`/api/v1/` 重复在第二次出现处截断；带 query 的污染在**第二个 `?`** 处截断

以下 GUI 细节仅适用于**必须**在 UI 里改的场景（如环境变量回填）：

## GUI 批量改请求 URL / 变量占位符（写主屏后台执行）
- **编辑器必须按可见过滤**：DOM 里每个打开过的 tab 都保留一个 `.public-DraftEditor-content`，非活动 tab 的 rect 全 0——读写前用 `e.offsetParent` 过滤出可见编辑器，否则会把替换写到别的请求上（曾因此静默污染一整批 URL）
- **workbench 切换检测用可见编辑器文本变化**（不要用 `document.title`）：点行前读一次可见编辑器文本，点后轮询直到文本变化（最多 ~3s）→ 变化后的文本就是该行请求的 URL；始终不变 = 文件夹/集合行。title 门不可靠：点击落偏会切到环境 tab（title 变 `dev - oneaix`）或 Spec 视图，title 永远对不上行名
- **`document.title` 的正确用法是归属而不是切换检测**：切换是否发生仍看可见编辑器文本变化；但切换确认后，`document.title`（形如 `Auth Change Password - oneaix`）是**当前打开请求名**的可靠标识——侧栏里 `Successful Response` / `Validation Error` 这类示例行点开的是**父请求**，父请求名相同的多行会指向同一个请求，用 title 做归属可以避免重复处理同一请求
- **sweep 前必须先展开整棵树**：只展开一部分时侧栏 DOM 只有几十行（顶层集合名），逐行遍历会“扫完却零命中”。先逐个点开所有集合/文件夹行（点前后比行数，变少就是折叠了需再点回），确认行数达到预期量级再开 sweep
- **点击一律 JS dispatchEvent 到行元素本身**：CDP `Input.dispatchMouseEvent` 按坐标点会被覆盖层截走（`document.elementFromPoint(x,y)` 返回 `split-view-view` div 而不是行元素），症状是点了没反应或切到无关 tab。用 `el.dispatchEvent` 发 pointerdown→mousedown→pointerup→mouseup→click 序列（clientX/Y 取元素 rect 中心）
- **文件夹/集合行点击会 toggle**：点前后比侧栏行数（`querySelectorAll('[data-testid="sidebar-row-name"]').length`），变少 = 把原来展开的折叠了，必须再点一次恢复，否则子行从 DOM 消失、sweep 提前 stall
- **定位用 (行名, 出现序号) 自顶向下滚动扫描**，绝不安存坐标快照——虚拟渲染 + 展开导致的行序漂移必然让坐标失效；同名行（Successful Response x N）按出现序号区分
- 批量脚本用 `/Users/fanzuquan/miniconda3/bin/python3` 跑（系统 python3 没有 aiohttp）；驱动脚本范式：逐行 JS 点击→编辑器文本变化门→读可见编辑器→替换→Tab blur→回读校验，每行处理完写进度文件
- **URL 编辑器的替换用 CDP editing command 全选**：该编辑器上 `execCommand('selectAll')` 只选中部分时，`insertText` 会把新值插到开头、旧值尾巴留在后面（`newurl + leftover`，如 `…/:eval_set_id/runs:eval_set_id/runs`）。可靠序列：JS 点击编辑器取焦点 → `Input.dispatchKeyEvent` `rawKeyDown`（`commands:['selectAll']`，keyUp 配套）→ `Input.insertText` → `Tab` 提交 → 回读全等才记 fixed。裸 Meta+A 键盘事件在该编辑器上选区长度为 0，别用
- **写失败行要有精确修复表**：把 errors 里的 `old`（干净原值）按路径规则换变量得到目标 URL，下一轮按行名覆盖写回；纯靠 `clean_url` 会把 `newurl+尾巴` 误判成已 OK（首段变量已正确）
- **编辑器状态写坏会弹 "Something went wrong" 错误页**：CDP `Page.reload` 即恢复（侧栏折叠回 7 个集合、云端数据无损）；诊断 UI 状态用 `Page.captureScreenshot` 存 PNG 再读图
- **改动会同步到团队云端**：批量前先全量审计（干净判据：URL = 单个 `{{var}}` + 单一路径，无重复拼接），批量后逐条回读；变量名也要核对——格式干净但用错集合变量的（如 file parser API 的请求带 `{{idp2BaseUrl}}`）审计正则抓不到，要按集合归属校验变量
- **用户在用电脑时全程后台执行**（不抢焦点、不 bring_to_front、不切 Space/前台）——JS dispatchEvent 直接点元素、不依赖窗口可见性，窗口在主屏被别的窗口盖住也能操作，这是用户明确要求的工作方式；但**窗口在非激活的 macOS Space（如桌面 3）时渲染暂停、点击无效**（第一下偶尔生效之后全失效），请用户把窗口拖回当前 Space（被盖住没关系）；屏幕休眠/锁定时 Electron 停止布局（rect 全 0），先 `caffeinate -u -t 3` 唤醒；窗口最小化时 `open -a Postman` 恢复
- **sweep 前确认侧栏是 Collections 面板**：`[data-testid="sidebar-panel-collection"]` 存在；若只见 `sidebar-panel-mock/monitor/...` 就点 `sidebar-tab-internal-dev-services`（Items in Cloud）或 `sidebar-panel-collection` 恢复。Specs 面板的行也用 `sidebar-row-name` 这个 testid——扫到 Spec 行会打开 api.raml Spec 视图并新建 spec
- **滚动扫描的 scroller 查找别用 `scrollHeight > 3000` 之类阈值**：集合全折叠时侧栏只有 ~700 高，会直接返回 no-scroller → sweep 第一轮就 stall。先在当前 DOM 找，找不到再找 `scrollHeight > clientHeight + 20 && clientHeight > 120 && rect.x < 330` 的容器滚动
- **污染 URL 修复**：追加型污染（`{{a}}/x{{b}}/x...`）在第二个 `{{` 处截断即为原 URL；`{{None}}/` 行按 DOM 归属（最近的在前集合行名）补变量；已知损坏行用精确覆盖表（如 mineru → `{{idp2BaseUrl}}/api/v1/docparser/engine/mineru`）
- **带 query 的 URL 用 `selectAll`+`insertText` 会残留尾巴**（`{{idpStudioUrl}}/api/v1/marking/presence?fileId=string/api/v1/marking/presence?fileId=string`）——Draft.js 把带 `?` 的内容切成多 block，只选中了第一段。可靠写法=**先清空再写入**：selectAll → Backspace → 回读确认编辑器为空 → `Input.insertText` → 回读全等 → Tab；回读不相等就重写一次，别把 `newurl+尾巴` 当成功
- **子节点（Successful Response / Validation Error）点开的是父请求的 workbench**，但可见编辑器可能仍停在兄弟请求上——写前先确认可见编辑器 URL 与该行父请求一致，否则会把 URL 写进相邻请求（v10 里 unresolved 的 `got` 全是兄弟请求 URL 就是这个信号）
- **Postman 会在会话中自动升级**（本例 11.119.3 → 12.42.3，渲染进程重启、Electron 38）：升级后旧的 CDP target 会失效，重新读 `DevToolsActivePort` + `/json`；升级后写入行为变化（新版本用 `commands:['selectAll']`+`Input.insertText` 才可靠）
- **全量审计脚本**：`scripts/audit_collection_urls.py`（逐行点开→读可见编辑器→落 JSON），批量前跑一遍拿到干净基线，批量后再跑一遍确认无 `{{baseUrl}}`/`{{None}}`/重复路径
- 变量占位符 ↔ 集合 ↔ 源码仓库 ↔ swagger 导入状态对照：references/collection-variable-map.md
- 云端 API（bifrost proxy）批量改 collection item 的 url、鉴权、JSON Patch 格式、本地 IDB 快照结构：references/postman-cloud-api.md
- 已验证 CDP 代码片段（定位点击 / 编辑器读写 / 截图 / 重载恢复）：references/cdp-snippets.md