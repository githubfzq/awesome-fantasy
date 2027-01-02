# Postman 变量占位符 ↔ 集合 ↔ 源码仓库对照（oneaix workspace, team pharmcube-ai, userId 25926822）

## 集合 → 专用主机变量 → 源码仓库 → 导入方式

| Collection | 专用变量 | 源码仓库 | 框架 / 导入方式 |
|---|---|---|---|
| checkbox detector | `{{checkboxUrl}}` | git.1datatech.cn:ai/ocr/1data_ocr_serving（a100 有克隆） | Flask（`deploy_checkbox_server.py`），无 swagger，手工建集合 |
| file forwarder | `{{fileForwarderUrl}}` | git.1datatech.cn:ai/ai-dev/file_forwarder（master 空，代码在 dev） | FastAPI；dev 分支路由（/upload_files）与集合路径（/upload-file/）不完全对应，疑 nginx 前缀或旧版本 |
| file parser API | `{{docParserUrl}}` | git.1datatech.cn:doc_auto/ai/doc_parser（3090_2 迁移快照有克隆，端口 8889） | FastAPI，openapi.json 导入（带 Successful Response/Validation Error 占位） |
| IDP Studio 数据标注平台接口 | `{{idpStudioUrl}}` | git.1datatech.cn:ai/ai-dev/idp_studio | FastAPI，/api/open 前缀，swagger 导入 |
| idp2 API | `{{idp2BaseUrl}}` | git.1datatech.cn:ai/ai-dev/idp2 | FastAPI，/api 前缀（api/v1/docparser 整棵树），swagger 导入 |
| layoutlm server API | `{{layoutUrl}}` | git.1datatech.cn:doc_auto/ai/layoutlm_shipping_order（本地无克隆） | FastAPI；comidity_classify（货物分类）已弃用 |
| ocr serve API | `{{ocrUrl}}` | git.1datatech.cn:ai/ai-dev/pocr_hps（a100 有克隆，gateway/app.py） | FastAPI，/general_ocr/end2end，swagger 导入 |

swagger 导入判据：集合里成对出现的 Successful Response / Validation Error 占位请求 = OpenAPI 导入自动生成；Flask 手工集合没有。

## 变量值基线（Windows 离线快照恢复，快照时间 2026-11）
- `ocrUrl` = http://127.0.0.1:38020（私有化 OCR，对应 /general_ocr/end2end）
- `idp2BaseUrl` = http://localhost:8010（另有容器网络主机名 http://idp2）
- `idpStudioAccessKey` / `idpStudioPassword`：vault secret 引用，明文不在任何本地缓存
- `layoutUrl` / `checkboxUrl` / `fileForwarderUrl` / `docParserUrl`：快照中也为空，无权威来源
- 6 个环境（beta/dev/feiliks/saas/zhongyuanhai/zhongyuanhai-dev）变量名一致、值曾全空；批量回填用 scripts/fill_env_values.py

## baseUrl 残留替换映射（人工改了一半的遗留）
- IDP Studio 数据标注平台接口：`{{baseUrl}}` → `{{idpStudioUrl}}`（tasks/component-templates/files/prompts/office 全家，约 29 处）
- idp2 API：`{{baseUrl}}` → `{{idp2BaseUrl}}`（api/v1/docparser 整棵树）
- layoutlm server API：`{{baseUrl}}` → `{{layoutUrl}}`（仅 Good Classify 1 处）
- file parser API：`{{baseUrl}}` → `{{docParserUrl}}`（仅 Successful/Validation 占位请求）
- 注意：`{{idp2BaseUrl}}` 曾在环境里定义了却没有任何集合引用——核对变量是否真被引用，别只看环境定义

## 污染恢复
- 干净 URL 特征：单个 `{{var}}` 开头 + 单一路径，长度 < 200
- 污染特征：旧 URL 与新 URL 重复拼接（Draft.js 选区失效导致追加）；变量名用错但格式干净的（跨集合串写）用归属校验抓
- 追加型污染在第二个 `{{` 处截断即为原 URL（如 `{{baseUrl}}/api/v1/docparser/engine/mineru{{layoutUrl}}/...` → `{{baseUrl}}/api/v1/docparser/engine/mineru`），再按路径规则换变量
- `{{None}}/` 行 = 变量名丢失的根路径请求：按侧栏 DOM 归属（该行之前最近的集合行名）映射回集合变量
- 恢复方式：点开请求 → focus URL 编辑器 → `execCommand('selectAll')` → `execCommand('insertText', 正确URL)` → Tab → 回读可见编辑器全文比对