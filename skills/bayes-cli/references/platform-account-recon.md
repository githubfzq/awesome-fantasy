# aillmp 平台账号资源摸底（复用 Chrome 登录态直连 API）

适用：盘点组织下数据集/模型/容器/部署/配额/镜像等基本情况。前提：用户已在 Chrome 登录 aillmp.cmft.com（VPN 已连）。不要重复让用户登录，也不要用 browser_exec——browser-harness 起的是独立临时 profile 的 chromium，没有登录态，访问 aillmp 会被弹到 cloud.cmft.com SSO 登录页。

## 第一步：确认登录态在用户 Chrome 里

- `osascript -e 'tell application "Google Chrome" to get URL of every tab of every window'` 找 aillmp 标签页。注意 osascript 只能看到最后激活 profile 的窗口，结果为空不代表没登录，先确认 profile。
- Chrome 配置目录被 macOS TCC 保护：终端（含 osascript do shell script）读不到 Cookies/Local State，cp/sqlite 全部 Operation not permitted。不要走解密 cookie 的路子。

## 第二步：启用「允许 Apple 事件中的 JavaScript」

- 探测：`osascript -e 'tell application "Google Chrome" to execute active tab of window 1 javascript "1+1"'`。报「通过 AppleScript 执行 JavaScript 的功能已关闭」时，请用户在 Chrome 菜单栏 查看 → 开发者 → 勾选「允许 Apple 事件中的 JavaScript」。这是唯一手工步骤，勾选即时生效。
- 执行 JS：`tell application "Google Chrome" to execute tab id <TID> of window id <WID> javascript "..."`；tab/window id 用 `get id of every tab of every window` 拿。复杂 JS 写临时文件再让 AppleScript `read POSIX file ... as «class utf8»` 传入，避免 shell 转义地狱。
- Chrome 的 execute javascript **不 await Promise**：async IIFE 返回空串。页面内查询用同步 XHR，或直接把 token 取出来用 curl。

## 第三步：取 token 并直连 API

- localStorage 键 `token` 是 200 字节左右的 JWT，REST 和 GraphQL 都认它作 `Authorization: Bearer`。取法（JS 已启用后）：在 aillmp 标签页里 `javascript "localStorage.getItem('token')"`。token 落临时文件用，不打印明文。
- 终端 curl 首次请求常 Connection reset（fake-IP TUN 首探抖动，与 bayes switch 同一现象）：包 3-5 次重试循环再判失败，不要当成网络配置问题。

### REST 端点（GET + Bearer，前缀 https://aillmp.cmft.com）

- 数据集与模型统一走 datasets 接口：`/api/users/{ns}/datasets?category=DATASET`、`?category=MODEL`（"模型"仓库就是 category=MODEL 的 dataset）。响应含 owner/creator/size/versions/permissions/public。
- 容器/工作空间：`/api/users/{ns}/jobs`；详情 `/api/users/{ns}/jobs/{id}` 含 resource（GPU 型号/卡数）、runtime（framework+version 即所用镜像）、metrics（实时内存/显存/利用率）、ssh/notebook/websocket links、datasets（绑定目录）。
- 部署：`/api/users/{ns}/servings`；详情含 active_versions（version/replica/status/resource/runtime/dataset_bindings），外网入口在 `links.http`。
- 项目：`/api/users/{ns}/projects`；配额：`/api/users/{ns}/quota`（storage_quota 单位 MB、computation_quota 单位分钟）。
- 打错路径返回 404 JSON，用响应体里的 `path` 字段核对；不是报权限问题。

### GraphQL（POST /gateway/graphql）

- 必须带 `Origin: https://aillmp.cmft.com` 和 `Referer: https://aillmp.cmft.com/console/{ns}/...` 头，否则 403 "Invalid CORS request"。introspection 被禁（GRAPHQL_VALIDATION_FAILED）。
- 常用 query：`Org($id)`（余额/成员席位数）、`OrgMembers($orgId,$page)`、`partyLimitationsQuery($username)`（数量限制）、`normalClusterRuntimes(type:[JOB], partyId:$id)`——partyId 传 null 返回**全平台运行时镜像列表**（即"容器镜像"；含 framework/version/device/deprecated/labels），传组织 ID 只返回组织自定义镜像。
- query 名与字段从 console 前端 chunk 抠：页面 HTML 的 `__NEXT_DATA__` 拿 buildId → `/_next/static/{buildId}/_buildManifest.js` 看路由 → 对应 chunk grep `query X(`。

## 页面文本兜底

- console 页面（`/console/{ns}/quota/{overview,history,charge,limitations}`、containers、servings、datasets、models、admin/runtimes）的数据在 XHR 里，performance resource entries 不一定捕得到；要看平台呈现口径时用 Chrome 新 tab 打开页面、执行 `document.body.innerText` 读文本、读完即关 tab。admin/runtimes 对无管理权限的成员只渲染菜单空壳。
- 配额数字口径：REST `available_minutes` 对应页面"可用"；页面"已用"出现负数是负债分钟数（debt_minutes），总额+负债=平台管理员给的永久配额，数字巨大属平台侧展示口径，如实转述即可。
