---
name: aliyun-oss-cli
version: 1.0.0
author: hermes
license: MIT
description: 安装/迁移/使用 ossutil 与 OSS 桶操作时。
tags: [aliyun, oss, storage, multi-machine]
metadata:
  hermes:
    tags: [aliyun, oss, storage, multi-machine]
    related_skills: [devops/herdr-pane-ops]
agent_created: true
---

# 阿里云 OSS CLI（ossutil）跨机器安装 / 迁移 / 使用

## When to Use
触发条件：用户提到 ossutil 安装/配置迁移、列出/上传/下载 OSS 桶、ossutil 命令报错排障，或要把 OSS 配置布到新机器上。

## 当前布点（操作前先 ssh 探活核对，勿盲信）
- **Mac 本机**：ossutil 2.4.1 在 `~/.local/bin/ossutil`；公司配置 `~/.ossutilconfig`，个人配置 `~/.config/ossutil/reese.config`
- **A100**（ssh 别名 `1data-a100`）：ossutil 1.x `/usr/bin/ossutil`，默认配置 + `/home/reese/.config/ossutil/reese.config` —— **配置的唯一可信源**
- **3090_2**（ssh 别名见 ~/.ssh/config，herdr machine 名 3090_2）：ossutil 1.x `~/.local/bin/`，两份配置同上
- 公司账号：公司桶 `daxllm-prod`（cn-shanghai）；个人账号：桶 `reese-file` 等

## 迁移流程（迁移配置到新机器时）
1. **连接走 ~/.ssh/config 别名，不直连裸 IP** —— 内网机器直连 IP 会超时，别名才带 ProxyJump。
2. **配置一律从 A100 拉取，不信任目标机已有配置** —— 目标机可能残留旧 AK，列举报 403 AccessDenied 'The bucket you access does not belong to you' 时先怀疑配置旧，直接用源配置覆盖再排查。
3. `scp` 源配置到目标机前先 `mkdir -p ~/.config/ossutil ~/.local/bin`；两份配置都要 `chmod 600`。
4. 目标机无二进制时：有外网按下面安装；无外网从已有机器 scp 二进制中转（Mac 当跳板：源机→Mac /tmp→目标机），装到 `~/.local/bin`（免 sudo）。
5. **双配置分别验证**：公司桶列举 `ossutil ls oss://daxllm-prod/`；个人账号 `ossutil ls oss://reese-file/ -c ~/.config/ossutil/reese.config`。只验一个不算迁移完成。

## 用法
- 公司桶：默认配置，直接 `ossutil ls oss://daxllm-prod/`。
- 个人账号：**每条命令都要 `-c` 指定配置**，否则用的是公司 AK。
- 列举账号所有桶：1.x 用 `ossutil ls oss://`；2.x 用 `ossutil ls`（无参数，`oss://` 会报 invalid oss path）。
- 公司 AK 没有 ListBuckets 权限：不带桶名的 `ossutil ls` 报 403 是权限设计，不是故障；指定桶名的操作不受影响。
- oss-cn-shanghai 是公网 endpoint，办公网之外也能连通；只有带 IP 白名单的桶才受限。

## 安装
- **macOS：brew 无 ossutil formula**，从阿里云 CDN 下：`https://gosspublic.alicdn.com/ossutil/v2/<ver>/ossutil-<ver>-mac-arm64.zip`（解压后拷到 ~/.local/bin，`xattr -d com.apple.quarantine`）。**先查 help.aliyun.com 的 install-ossutil 文档拿准确版本号和文件名**，别猜 URL 模式 —— CDN 文件名跨版本有差异（darwin-/mac- 前缀变过）。
- Linux：可直接复用已验证机器上的二进制（scp 中转），或官方 install.sh。

## 坑
- ossutil 2.x 报 `region must be set in sign version 4`：配置文件补一行 `region=cn-shanghai`（V4 签名强制要求，1.x 配置迁移过来必须补；1.x 忽略该字段，加了不影响）。
- 版本语义差异集中在这里：配置兼容、列桶语法、`-e`（endpoint）≠`-c`（config），传错会把文件路径当 endpoint，报 DNS lookup 失败。
- 迁移后先跑一条真实列举命令拿硬证据，只看文件存在不算验证。