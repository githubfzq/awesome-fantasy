---
name: docker-registry-pull-resilience
description: Docker 拉取几 GB 的镜像层反复失败时，改用支持 Range 的镜像源做并行分片下载
agent_created: true
---

# Docker 大镜像拉取韧性

## 症状
`docker pull pytorch/pytorch:1.8.0-cuda11.1-cudnn8-devel`（约 8 GB）反复失败：
- `failed to copy: read tcp ...: connection reset by peer`
- `failed to copy: read tcp ...: connection timed out`
- `failed to copy: invalid input: magic number mismatch`（镜像源返回了坏数据）
- `error from registry: 上游限流，请稍后重试`

已下载的层会保留，所以**多次重试 + 换镜像源**通常最终能凑齐。
本机成功路径：`docker.m.daocloud.io`（daemon 的 registry-mirrors 里也配了它）。

## 更快的办法：daocloud 直连 + 并行 Range
**不要走本机 HTTP 代理**（127.0.0.1:29808）——直连快约 10 倍。

daocloud 认 `Range`：
```bash
TOK=$(curl -sS "https://m.daocloud.io/auth/token?service=docker.m.daocloud.io&scope=repository:<repo>:pull" \
      | python3 -c "import json,sys;print(json.load(sys.stdin)['token'])")
curl -sSL -H "Authorization: Bearer $TOK" -H "Range: bytes=0-20971519" \
     "https://docker.m.daocloud.io/v2/<repo>/blobs/sha256:<digest>" -o part.bin
```
（注意 token 要从 `m.daocloud.io/auth/token` 取，不是 `docker.m.daocloud.io`；
大 blob 返回 307，要 `-L` 跟随到真实存储域名。）

分片并行 + 断点续传后拼接，校验 sha256，再打成 docker-archive
（`manifest.json` + 各 layer 文件）用 `docker load` 导入。

## 参考实现
`/home/reese/.hermes/cache/scratch/range_fetch.sh`（分片下载 + sha256 校验）
`/home/reese/.hermes/cache/scratch/fetch_image.py`（拉 manifest → 逐 layer 下载 → 打 tar）

## 镜像源可用性（本机）
| 源 | 直连 | 备注 |
|---|---|---|
| docker.m.daocloud.io | ✅ 支持 Range、快 | 首选 |
| docker.1panel.live | ✅ 但不认 Range | 只能整体下 |
| docker.1ms.run | ⚠️ 429 限流 | |
| auth.docker.io / registry-1.docker.io | ❌ 经代理 503 | |

私有仓库 `harbor-prod-registry.cn-shanghai.cr.aliyuncs.com`（1data-cube/*）本机网络不通、
`registry.cn-shanghai.aliyuncs.com/1data-cube/*` 无凭据拉不到。
