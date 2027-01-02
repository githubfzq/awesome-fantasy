# Postman 桌面版云端 API（bifrost proxy）

批量改 collection 里成百上千条请求 URL 时，**GUI 逐行点改是错的工具**（示例节点根本点不到，同一父请求会被反复编辑）。改走 Postman 自己的云端 API：一次遍历、一次批量 PATCH。

## 0. 为什么不用公开 API

`api.postman.com` 需要真正的 API Key（`X-Api-Key`）。桌面版 `users.auth.access_token` 是**会话令牌**，拿它当 API Key 会返回 `401 Invalid API Key`。别在公开 API 上浪费时间。

## 1. 传输层：bifrost 网关

所有云端调用都走一个网关，POST JSON：

```
POST https://bifrost-https-v4.gw.postman.com/ws/proxy
Content-Type: application/json
x-access-token: <users.auth.access_token>
x-entity-team-id: <teamId>
x-app-version: <desktopVersion>

{"service": "<service>", "method": "<METHOD>", "path": "<path>", "body": <optional>}
```

- `service: "collection"` 是 collection 相关全部端点
- 响应形如 `{"data": {...}}`
- 代理路径白名单严格：路径写错 → `invalidPathError`；service 写错 → `invalidServiceError`

> 网关 host 会随版本变（v4/v10 见过）。抓一次真实流量最稳：`Network.enable` + 过滤 `bifrost` 关键字；或从 app bundle 里 grep `bifrost-`。

## 2. 令牌与 workspace id 从哪来

`storage/userPartitionData.json` 的 `users{}` **可能是空的**。真实令牌在 IndexedDB：

- DB 名：`postman-app`；object store：`users`；记录 `auth.access_token`、`auth.multi_login_token`
- `syncserver_url` / `http_gateway_url` 字段指向实际 sync 主机
- workspace id：在 URL query（`?userId=…&teamId=…`）或 IndexedDB DB 名单里（如 `25926822-<workspaceId>-Cloud-<hash>-v3-collections`）

在页面上下文里读 IndexedDB 再直接 `fetch` 网关最省事（token 不出页面）。

## 3. 端点清单（service 均为 `collection`）

| 用途 | method | path | 必需 header |
|---|---|---|---|
| 列 workspace 下所有 collection | GET | `/v3/collections/?workspace=<workspaceId>` | `X-Entity-Type: collection` |
| 取单个 collection 骨架 | GET | `/v3/collections/<collId>` | `X-Entity-Type: collection` |
| 取某 collection 的直接子节点 | GET | `/v3/collections/<collId>/items/` | `X-Entity-Type: collection` |
| 取单个 item（请求/示例） | GET | `/v3/collections/<collId>/items/<itemId>` | `X-Entity-Type: http-request` 或 `http-example` |
| **改 item 的 url** | **PATCH** | `/v3/collections/<collId>/items/<itemId>` | 同上 |
| **新建 collection** | **POST** | `/v3/collections/?workspace=<ws>` | body `{name, variables:[...]}`（不能带 items） |
| **新建 item** | **POST** | `/v3/collections/<collId>/items/` | body `{$kind:'http-request', name, method, url, headers, body?, position:{parent:{id:collId,$kind:'collection'}}}` |

要点：
- **列表端点是 `/v3/collections/?workspace=…`**，参数名是 `workspace`（写 `workspace-id` 会报 `missing parameter 'workspace'`）
- collection 骨架里的 `items` 只有 `{id, $kind}` 引用（partial），**真正的 url 在 item 上**，要按子树递归 GET
- 子节点列表端点是 `<collId>/items/`（**带尾斜杠**）
- item 类型不匹配会报 `INVALID_ENTITY_TYPE`；合法值：`collection, http-request, http-example, graphql-*, grpc-*, mqtt-*`

## 4. 写：JSON Patch

写端点是 **PATCH**，body 是 RFC-6902 数组：

```json
{"service":"collection","method":"PATCH",
 "path":"/v3/collections/<collId>/items/<itemId>",
 "body":[{"op":"replace","path":"/url","value":"{{idpStudioUrl}}/api/v1/auth/login"}]}
```

- `path` 是 item 内的 JSON 指针，url 字段就是 `/url`
- 成功返回 200 且 `data.url` 已是新值——**立刻 GET 回读校验**，别信写请求自己的返回
- 幂等：已是目标值就跳过，避免无谓写入
- `POST`/`PUT` 到同一路径会 `invalidPathError`（写只允许 PATCH）

## 5. 本地 IndexedDB = 权威快照（用来盘点和定位）

collection 数据在另一个 DB：

- DB 名：`25926822-<workspaceId>-Cloud-<hash>-v3-collections`
- object store：`v3-collections`，key = item id，value 形如 `{value:{id,name,$kind,url,collectionId,parentId,…}, version, id}`
- `$kind` 取值：`collection`（文件夹/集合）、`http-request`（真请求）、`http-example`（Successful Response / Validation Error）
- **每个 example 有自己的 `url` 字段** —— GUI 点不到它们，只有 API 能改
- `value.collectionId` 给出归属集合，`value.parentId` 给出父节点

用它做三件事：
1. **盘点**：一条 SQL 式的遍历就能列出全部 item 及 url，找出 `{{baseUrl}}` / `{{None}}` / 重复拼接
2. **归属判定**：按 `collectionId` 把请求映射到集合 → 集合映射到变量名
3. **生成修复表**：同名请求（不同路径）只能靠 id+路径区分，名字会撞

### 直接改 IndexedDB 没用

本地 `put` 改完 `Page.reload` 会被云端同步**覆盖回旧值**。本地库是缓存不是真相，别在这里做写入。

## 6. collection 级变量

`GET /v3/collections/<collId>` 的 `variables` 数组：

```json
"variables":[{"key":"baseUrl","value":"/","disabled":false,"secret":false}]
```

`{{baseUrl}}` 就是**集合级变量**，不是环境变量。所以“把 baseUrl 换成按服务区分的变量名”有两种做法：
- 改请求 url（逐条 PATCH）——精确，但要枚举
- 改集合变量键名（集合级一次写入）——粗，但影响面是整个集合

用户想“每个 collection 用不同变量名”时，改请求 url 更可控：集合→变量的映射固定一套（见 references/collection-variable-map.md）。

## 7. 端点格式怎么查出来的（通用方法）

不用猜：桌面版主 bundle 里就有真实调用。

1. `document.querySelectorAll('script[src]')` 里找 `requester-desktop-*.min.js`
2. `fetch` 该 js，grep `v3/collections` / `v3/items`
3. 上下文里能直接读到 `method`、`path` 模板、`X-Entity-Type` 头和 body 组装方式

例如 `V3CloudService~updateItem` 的实现就是 PATCH + JSON Patch。这比试错快一个数量级。

## 8. 批量脚本骨架

```python
for coll in collections:                      # GET /v3/collections/?workspace=…
    stack = [coll.id]
    while stack:                              # 递归 GET <collId>/items/
        for child in api.get_children(stack.pop()):
            if child.$kind == 'collection': stack.append(child.id)
            else: items.append(child)
    for it in items:                          # GET item → PATCH url
        if is_bad(it.url): api.patch_url(it.id, target_for(it.url))
```

- 目标 URL 计算：按路径特征选变量名（`/api/v1/docparser` → idp2BaseUrl，`/api/v1/` → idpStudioUrl…），再把旧路径原样拼在 `{{var}}` 后
- 每次写完校验 `data.url` 是否全等，不等记 errors
- 进度落 JSON 文件，便于中断续跑

现成脚本（已实战验证）：
- `scripts/batch_fix_cloud.py`——批量改 URL。`--map var_map.json` 传集合→变量映射，`--dry-run` 只算不写。令牌从 CDP 页面内的 IndexedDB 读取，不落盘、不回显
- `scripts/verify_cloud_urls.py`——全量云端回读校验

## 9. 实战验证结论（2026-12）

一次完整跑通的规模与结果：

- 7 个 collection / **476 个 item**（150 个 http-request + 326 个 http-example）
- 识别出 **234 个待改**（`{{baseUrl}}` 占位、重复拼接污染、`{{None}}`）
- 批量 PATCH **115 处**（其余已合规或变量正确），**0 跳过、1 个 item 读取失败**
- 全量回读：**476/476 验证通过，残留异常 0**

### 变量归属最终结果

| Collection | 变量 | 请求数 |
|---|---|---|
| IDP Studio 数据标注平台接口 | `{{idpStudioUrl}}` | 78 |
| idp2 API | `{{idp2BaseUrl}}` | 51 |
| file parser API | `{{docParserUrl}}` | 14 |
| layoutlm server API | `{{layoutUrl}}` | 3 |
| file forwarder | `{{fileForwarderUrl}}` | 2 |
| checkbox detector | `{{checkboxUrl}}` | 1 |
| ocr serve API | `{{ocrUrl}}` | 1 |

### 判据（is_bad）

格式干净但**变量用错集合**是纯正则抓不到的，审计要按集合归属校验：

- `{{baseUrl}}` / `{{None}}` 出现
- `{{` 出现多于 1 次
- `/api/v1/` `/api/open/` `/api/v1/docparser` 重复出现（追加型污染）
- `?` 出现多于 1 次（带 query 的污染：`…?fileId=string/api/v1/…?fileId=string`）
- 变量名不在 7 个合法变量集合内

### 污染 URL 的还原

追加型污染（`{{a}}/x{{b}}/x…`）在**第二个 `{{` 处**截断即为原 URL；`/api/v1/` 重复时在第二次出现处截断；`?` 重复时在第二个 `?` 处截断。还原后再套变量规则。

### 几个实测细节

- **collection 级 `variables` 里的 `baseUrl` 改不掉**：`PATCH /v3/collections/<collId>` 路径合法但报 `invalid data in request body`（body 格式未知）；改集合变量需要另一套格式。**绕过办法**：请求 url 全部改成具体变量后，集合里的 `baseUrl` 就没人引用了，建议直接在 UI 里手工删掉
- **写 item 的 PATCH 只需 `/url` 一个字段**，不要试图 PATCH 整个 item（`/v3/items/<id>` 无 PUT/POST 权限）
- **校验必须并发**：476 个 item 串行拉取超过 5 分钟超时；用 12 个 worker + 60 条一批
- **本地 UI 改的值不会立刻上云**：改完 UI 后云端 GET 读到的还是旧值（实测 `Auth Change Password` UI 已改、云端仍是 `{{baseUrl}}`），所以“UI 已改”不等于“已持久化”，**以云端回读为准**
- **改完云端后本机 UI 需刷新**（或重启 Postman）才能看到新值；本地 IndexedDB 里仍是旧快照

## 10. 环境变量（environments）：本地 IDB 可读，bifrost 代理没有这个 service

- 环境数据在独立 DB：`<userId>-<workspaceId>-Cloud-<hash>-environments`，object store `environments`（另有 `environments_backup_v1`）
- 每条记录 value 形如 `{id, name, color, uid, owner, updatedAt, values: [{key, enabled, type, value}]}`；`values[].value` 就是变量值（常见为空串）
- 用 `service: 'environment' / 'environments' / 'workspace'` 打 `/v3/environments/?workspace=…` 一律 `invalidServiceError` → 网关不开放环境端点：**读**用本地 IDB 快照，**写**（回填环境变量值）走 UI 的 CDP 路径（见 SKILL.md「写入：回填环境变量值」与 `scripts/fill_env_values.py`）
- **IDB 的 `values[].value` 是「初始值」，UI 表里改的是「当前值」(`sessionValue`)**：UI 写完 IDB 回读仍是空串——不要用 IDB 校验 UI 写入，校验只能 `Page.reload` 后在 UI 表里读

## 11. 新建 collection / item / 环境（实战配方）

### 新建 collection（云端 API）

```json
POST /v3/collections/?workspace=<ws>
{"name": "daxllm sglang (OpenAI)", "variables": [{"key": "daxllmBaseUrl", "value": ""}]}
```

- body 只能放 `{name, variables}`；带 `items` → 400 `unexpected field 'items'`（请求只能之后逐个 createItem）
- `variables` 里 `secret: true` 的条目不能带 `value` 字段 → 400 `unexpected field 'variables.N.value'`；先只建非 secret 变量，secret 变量到环境/集合里再加
- 返回 `data.id` 是 24 位 hex（老 item 是 `<userId>-<uuid>` 形式），照用即可
- collection 级变量留空不会挡路：环境变量同名时优先取环境值

### 新建 item（请求）

```json
POST /v3/collections/<collId>/items/
{"$kind": "http-request", "name": "Chat Completions", "method": "POST",
 "url": "{{daxllmBaseUrl}}/v1/chat/completions",
 "headers": [{"key": "Authorization", "value": "YOUR_API_KEY_HERE"}, {"key": "Content-Type", "value": "application/json"}],
 "body": {"type": "json", "content": "{...}"},
 "position": {"parent": {"id": "<collId>", "$kind": "collection"}}}
```

- 201 + `data.id`；变量占位符原样保存，不需要转义
- **body 内部格式**（GET 单条 item 回读确认）：JSON `{"type":"json","content":"<json字符串>"}`；表单 `{"type":"formdata","content":[{"key","value","type":"text"},{"key","type":"file","src":[]}]}`（file 项不写字段名 formdata，统一叫 content；GET 回读时 file 项保留在 content 里）。query 参数直接拼进 url 字符串（`?a={{a}}`）即可，不必用 queryParams 结构
- **真实文件冒烟**：新建 item 时 file 项写绝对路径数组 `{"key":"file","type":"file","src":["/abs/path/test.pdf"]}`，201 后回读 `body.content` 确认。不要 PATCH 已有 item 的 body（当前版本对完整 item/部分 body 都易报 400）；需要换文件时新建一条 smoke item 最稳。发请求走 UI：`Page.reload` → 点侧栏 `sidebar-row-name` → 点第一个可见 `Send` → 轮询 `document.body.innerText` 的 HTTP 状态与 JSON 响应。
- 网关 host 2026-12-31 已是 `https://bifrost-https-v10.gw.postman.com`（从 IDB users 记录的 `http_gateway_url` 读，别硬编码）
- **Example 也是 collection item**：`$kind:"http-example"`，通过 `POST /v3/collections/<collId>/items/` 创建，`position.parent={id:<requestId>,$kind:"http-request"}`；body 直接放完整 example 对象（`name` + `request` + `response`，可带 `$kind`，去掉 `id`）。UI 里响应区 `Save Response` 会保存到**当前 active request** 下；要把 example 移到另一个 request，按上面 API 重建到目标 request 后再 DELETE 旧 example 与临时 request。
- 建完本机 UI 要 `Page.reload` 才看到新 collection 与子请求（侧栏重新加载后出现）
- 建完用 `GET /v3/collections/<collId>/items/` 回读，核对 method/url/headers 数量；注意 items 列表端点返回骨架（无 body），body 要单查 `items/<itemId>`（回读里表单字段在 `body.content`，不在 `body.formdata`）
- **改集合级变量名 = 重建集合**：`PATCH /v3/collections/<collId>` 改 variables 会 400（格式未知，见 §9）。集合刚建、无其他定制时，正确做法是：新建同名集合（带上新变量名）→ 重导全部 items → 回读校验 URL 无旧变量 → `DELETE /v3/collections/<旧collId>`（204）。比 21 条 PATCH 更省且保证无残留

### 从 OpenAPI/Swagger 导入集合（无 GUI 配方，实测全链路跑通）

不用 Postman 的 GUI 导入器，直接把 openapi.json 翻译成内部 item 格式批量 createItem：

1. 拉 `openapi.json`，每个 `(path, method)` 生成一条 item：`name` 用 `summary`（先断言唯一，撞名会建出两个同名节点没法区分）；`url = "{{baseUrl}}<path>"`，query 参数直接拼 `?a={{a}}`
2. body 翻译：`application/json` → `{"type":"json","content":"<示例JSON字符串>"}`（用 schema properties 的 default/example 生成示例）；`multipart/form-data` → `{"type":"formdata","content":[...]}`，`format:binary` 的属性 → `{key,type:"file",src:[]}`，其余 → `{key,value,type:"text"}`。multipart 不要手写 Content-Type 头（boundary 由 Postman 自动生成）
3. 先建集合（带 `variables:[{key:"baseUrl",value:"http://127.0.0.1:9005"}]`），再逐条 POST item；全部 201 后 GET items 回读校验条数与 URL
4. `Page.reload` 后在侧栏展开集合，用 `sidebar-row-name` 枚举确认请求可见

### 环境（新建 / 改名 / 加变量）

环境没有云端 API，只能 UI：

- **加变量**：点表尾 `Add variable` 的 `.editable-cell`（Draft 编辑器）→ `Input.insertText` 变量名 → `Tab`（焦点自动进同一行 value 单元格）→ `Input.insertText` 值 → `Tab`。空值（如占位 api key）直接 Tab 过
- **改已有变量名**：点该行 `td[data-column-id="key"] .editable-cell` → `commands:['selectAll']` + Backspace + `Input.insertText` 新名 → Tab；Tab 后焦点可能落到按钮，value 单元格要单独点
- **新建环境**：对 `[data-testid="sidebar-create-new-button"]` 发完整 pointerdown→mousedown→pointerup→mouseup→click 序列（裸 `.click()` 不弹菜单）→ 菜单项文本 `Environment`（同名节点取最后一个）→ 新 tab 标题 `New Environment`
- **环境改名**：`input[data-testid="aether-breadcrumb-rename-input"]`，用原生 value setter + `input` 事件 + keydown Enter；`document.title` 会滞后/变回 Postman，以 breadcrumb 文本为准
- **校验**：`Page.reload` 后看 breadcrumb 是目标环境 + 读该行 value 单元格文本
- 打印含双花括号变量的字符串会被安全层打码，校验写入值用布尔/长度断言（startswith / len），别打印原文
