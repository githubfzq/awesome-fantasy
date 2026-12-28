---
name: codex-magpie-model-picker
description: 排查 codex /model 选型列表里不出现本机 magpie 模型、只剩 OpenAI 内置模型的问题。
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    tags: [codex, magpie, models, picker, proxy, gateway]
    related_skills: [magpie-cli, local-llm-gateway-config]
---

# codex + 本机 magpie：模型列表拉不到（只剩内置目录）

## When to Use

- codex TUI 的 `/model` 选择器里只有 OpenAI 内置模型（GPT-6.2-Sol 等），
  看不到本机 magpie 的 `remote-magpie/*`、`auto/glm-*`。
- codex 顶部出现 "Warning: OpenAI base URL is overridden to ..." 且以为这是列表为空的原因。
- daemon 日志反复出现 `failed to refresh available models: request timed out`。

## 症状

codex TUI 里 `/model` 只列出 OpenAI 内置模型（GPT-6.2-Sol / GPT-5.6-Luna 等），
看不到 `remote-magpie/*`、`auto/glm-*` 等本机 magpie 模型；同时顶部红字提示：

```
Warning: OpenAI base URL is overridden to http://127.0.0.1:3425/backend-api/codex.
Selecting models may not be supported or work properly.
```

## 根因（2026-11-18 实测，codex-cli 0.169.0 / app-server 0.169.1）

**不是 codex 不支持自定义 base URL，而是模型目录请求被 HTTP 代理吞掉。**

1. `openai_base_url` 指向 `http://127.0.0.1:3425/backend-api/codex`。
2. codex 拉模型目录走 `GET <base_url>/models?client_version=...`，
   超时上限 `MODELS_REFRESH_TIMEOUT = 5s`（`codex-rs/model-provider/src/models_endpoint.rs`）。
3. 本机环境有 `HTTP_PROXY/HTTPS_PROXY/ALL_PROXY`（本例 127.0.0.1:20808 的 gost），
   且 **NO_PROXY 未包含 127.0.0.1** → 回环请求被丢给代理。
   实测：直连 3.0s 返回 200；经代理 24.5s 才返回 → 必然超过 5s 超时。
4. 目录拉取失败 → codex 回落到**内置 bundled 目录**（`codex debug models --bundled`，
   14 个 OpenAI 模型）→ 选择器里只有内置模型。
5. 顶部的 base URL 警告只是"你改了 base_url"的通用提示，**与列表为空无因果关系**，
   不要照着它去查 codex 的 provider 支持。

诊断命令：

```bash
codex debug models            # 当前实际生效目录（CLI 进程）
codex debug models --bundled  # 内置回退目录
```

对比两者即可确认"被回退到内置目录"。

## 关键差异：CLI 能拉到，daemon 拉不到

TUI 走的是后台 app-server daemon，**daemon 进程的环境变量在它启动那一刻就固化了**。
daemon 的 env 里没有 NO_PROXY（陈旧环境），所以只有 daemon 拉不到目录，
而你手敲的 `codex debug models`（继承当前 shell env）能拉到 155 个模型。

```bash
tr '\0' '\n' < /proc/$(pgrep -f 'app-server --managed-daemon')/environ | grep -i proxy
```

## 修复

**方案 A（推荐，治本）**：把回环地址排除出代理。

```bash
# ~/.bashrc
export no_proxy="${no_proxy:+$no_proxy,}127.0.0.1,localhost,::1"
export NO_PROXY="$no_proxy"
```

改完必须**重启 daemon**（它不会自己更新 env）：

```bash
codex app-server daemon restart
```

验证：清掉缓存再开 TUI，`/model` 应出现 `remote-magpie/*`、`auto/glm-*`。

**方案 B（消除警告 + 独立 provider）**：不用 `openai_base_url`，改用具名 provider
并显式给 `model_catalog_url`（自定义 provider 允许非 ChatGPT 主机）。

```toml
model_provider = "magpie"
model = "remote-magpie/auto/gpt-6.1-sol"

[model_providers.magpie]
name = "magpie"
base_url = "http://127.0.0.1:3425/v1"
model_catalog_url = "http://127.0.0.1:3425/backend-api/codex/models"
wire_api = "responses"
experimental_bearer_token = "magpie"
http_headers = { "x-openai-actor-authorization" = "magpie" }
```

注意 `model_providers.openai.model_catalog_url` 只允许 ChatGPT 官方主机，
第三方主机必须另建具名 provider（`merge_configured_model_providers` 会直接报错拒绝）。

## 坑

- **模型 id 会被 codex 改写**：codex 把 `auto/gpt-6.1-sol` 改写成 `group/auto-gpt-6-1-sol`
  再发给 magpie，magpie 认不出 → `404 magpie knows no model "group/auto-gpt-6-1-sol"`。
  用 `remote-magpie/auto/gpt-6.1-sol` 这种带 vendor 前缀的 id 才能透传成功。
  查 magpie 实际收到什么：`curl -s http://127.0.0.1:3425/v1/magpie/usage/requests?limit=20`
  （字段 `model`=codex 改写后的，`req`=magpie 实际解析的）。
- **改 `model_catalog_url` 不影响推理路由**：推理仍按 `base_url` 走。
  `base_url` 指向 `/v1` 时 codex 会打 `/v1/responses`（OpenAI 兼容，模型 id 透传）；
  指向 `/backend-api/codex` 时会打 `/backend-api/codex/responses`，两条路都验证过可用。
- **上游 chatgpt.com 不通**：本机直连 `chatgpt.com` 超时，codex 内置的 chatgpt MCP 报
  `HTTP 502` —— 那是 codex 自带的 MCP，与本机网关/记忆库无关，勿误判为故障。
- daemon 日志里 `failed to refresh available models: request timed out` 周期出现 = 目录刷新一直失败。
