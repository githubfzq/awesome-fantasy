---
name: magpie-library
description: Magpie 资源库管理：RTK 压缩、Hooks、子代理、指令/技能分发。
version: 1.0.0
author: hermes
license: MIT
metadata:
  hermes:
    tags: [magpie, library, rtk, hooks, subagents]
    related_skills: [magpie-mcp]
---

# Magpie 资源库（Library）

## When to Use

- 要给某个 agent 装 RTK（省 shell 输出 token）、开/关 Library 里的 Hooks、子代理、billion-context。
- 要查某个 agent 到底拿到了哪些指令/技能，或某个 hook 装到哪个文件里了。
- 有人问「远程连本网关的 agent 会不会继承本机的这些配置」。

## 概览

Magpie（/Applications/magpie.app，网关 127.0.0.1:3425，官网 usemagpie.ai）把指令、MCP 服务器、技能、Hooks、子代理、RTK、billion-context 集中放在 Library 页，每项勾选哪些 agent 就写进那些 agent 自己的配置文件（用该 agent 的格式）。CLI：`/Applications/magpie.app/Contents/MacOS/magpie`。

MCP 服务器 / Router / hub 部分见技能 `magpie-mcp`；本技能覆盖其余标签。

## 核心通则

- **Library 不在 agent 与内容之间加一层**：magpie 只负责把内容写进 agent 的文件，什么时候用由 agent 自己决定。
- **每个 agent 一份**：写入位置是 agent 自己的配置目录，跟随 agent 自己的环境变量（`CLAUDE_CONFIG_DIR`、`CODEX_HOME` 等）。agent 重启才读到改动。
- **只改自己写的**：magpie 记录自己写过什么，只回收自己的条目；被你手改过的文件归你，不再被覆盖。所有替换先备份到 `~/.config/magpie/backups/`（保留 30 份）。
- **改动后重写**：`magpie library sync` 把 Library 重新写进所有 agent。
- **本机 vs 全局**：MCP 服务器可用 `magpie library mcp local <name> on` 固定只在这台电脑；技能可用 `magpie library skill off-here/on-here` 同理。

## 标签速查

| 标签 | 作用 | 关键命令 |
|---|---|---|
| 指令 | 每次会话开头 agent 读到的文字（团队规则等） | `magpie library instructions [set\|agents\|extra\|memory]` |
| MCP 服务器 | 集中登记 MCP server 并分发 | 见技能 `magpie-mcp` |
| 技能 | SKILL.md 文件夹，符号链接或副本分发 | `magpie library skill agents\|router\|update\|how\|where` |
| Hooks | 通用事件（轮末/工具前后/收到提示词/会话开始）在各 agent 的方言里落地 | `magpie library` 页 Hooks 标签 |
| 子代理 | 名字+描述+提示词(+可选模型)写成文件放进各 agent 的子代理目录 | 只 Codex 支持给子代理指定模型 |
| RTK | shell 命令经 rtk 压缩输出以省 token | 见下节与 `references/rtk.md` |
| billion-context | 折叠长会话早期对话保持上下文窗口 | `magpie library` 页 billion-context 标签 |

## RTK 速查

```bash
magpie library rtk              # 状态：版本/路径/每个 agent 的 on-off/省了多少 token
magpie library rtk install      # 安装（Homebrew/winget/官方脚本），内部超时 5 分钟
magpie library rtk on|off <agent>
magpie library rtk upgrade      # 按原安装渠道升级
magpie library rtk path         # 把 rtk 放进 agent 启动时拿到的 PATH
```

**RTK 是纯本地机制，与网关无关**：它靠改写 agent 即将执行的 shell 命令（`git status` → `rtk git status`）并压缩输出来省 token，hook 写在该 agent 自己那台机器的配置文件里，状态是**读文件**得出的（不进 library.json、不跨机同步）。因此：

- 远程 agent（用 gateway key 连你 Mac 的 3425 网关）**不会**继承你本机的 RTK；它想省 token 必须在它自己机器上装 rtk 并开 hook。
- 网关只做模型路由，管不到 agent 的 shell。
- 装完务必确认 `rtk` 在 **agent 自己的** PATH 上（`magpie library rtk path`），否则 hook 按名调用 `rtk` 会失败，表现为「magpie 显示已开启但每条命令都失败」。

版本门槛（不同 agent 需要的 hook 从哪个 rtk 版本才有）：Hermes ≥0.51、Codex ≥0.50、Antigravity ≥0.51、Droid ≥0.44、OpenCode 2 ≥0.52。老版本 magpie 会拦下并说明原因。

## 技能跨机聚合（每机自治）

Magpie 的 Library 是**每台机器各自一份**的 `~/.config/magpie/library.json` + `library/skills/`；它不跨机自动同步。

**拓扑（用户定调）**：技能**在各自的机器上维护，各自机器上有各自的 magpie 程序**——不要把某一台机器当技能中枢。每台机的 magpie Library 从**该机自己的** git 克隆（GitHub 个人库 / GitLab 公司库）取内容，再分发给该机的各 agent；**跨机的内容一致性由 git 仓库负责，不由 magpie 负责**。下面手段 1/2 是主路，3/4 只在明确需要跨机共享时用。

建库配方与冲突处理见 `references/per-machine-library.md`，可直接跑的建库脚本见 `scripts/seed-library.py`。

### 1. 符号链接分发（最快，已验证）
`magpie library skill take-over <name>` 把 agent 目录里的技能收进 library（会**移走**原文件，`home` 字段记原路径），`magpie library skill agents <name> hermes,claude,codex` 把它写成各 agent 技能目录里的**符号链接**指向 `~/.config/magpie/library/skills/<name>`。
实测（Mac 0.1.6996）：take-over `context7-mcp` 后 `~/.hermes/skills/context7-mcp -> ~/.config/magpie/library/skills/context7-mcp`，`hermes skills list` 中 Source=local。旧版 magpie（0.1.17xx/0.1.18xx）**没有** take-over/hand-over/router/pick/diff/where/auto-update 等子命令，只有 agents/how/keep-own/rm/update/use-library。

### 2. Hermes 直接扫 Magpie 的共享目录（已落地）
Magpie 往 `~/.agents/skills` 投放技能；Hermes 只要在 `~/.hermes/config.yaml` 里加：
```yaml
skills:
  external_dirs:
    - ~/.agents/skills
```
就会把该目录当外部技能源（进索引、skills_list、skill_view、斜杠命令），优先级低于本地 `~/.hermes/skills`。改配置前先备份（`config.yaml.bak.external-dirs-<ts>`）。四台机器（Mac/a100/3090_2/3090）已全部加上并验证：a100 技能数 118→145、3090 出现 Source=external 的条目、3090_2 的 ce-* 系列（原本只在 `~/.agents/skills`）被 Hermes 读到。

### 3. 加密同步把 library 复制到各机
`magpie github|webdav|s3|drive on ... library=yes`（同 passphrase）让各机 magpie 的 library 保持一致；或 `magpie backup` 出加密文件 → 各机 `magpie restore --no-agents`（保留本机 provider/agent 模型设置，只带入 library）。token/passphrase 只在交互式提示里输入，不能走命令行。

### 4. 跨机拉取技能包（仅在明确需要时）
源机 magpie 开着「Share on local network」时，别的机器带 gateway key 可取：
`GET /v1/magpie/skills.tar.gz`（tar 内含 `.magpie-skills` 清单 + 各技能目录）
`GET /v1/magpie/skills/pull.sh`（一段 shell：默认写 `~/.agents/skills` 和 `~/.claude/skills`，可用 `MAGPIE_SKILLS_DIRS` 改目录、`MAGPIE_KEY` 带 key）
关键限制：**必须从另一台机器访问**。本机用自己 gateway key 请求这两个 URL 一律 403（"given only to another computer"）。局域网内经 Mac 真实 IP（如 10.10.126.118:3425）访问有效；经 frp 回环端口 13425 访问也会被当作同一台机器而 403——回环隧道只能用于模型 API，不能取技能包。
落地时的安全规则：pull 会跳过本地已有同名目录、自己改过的目录、非本中枢拉来的目录，只覆盖「本中枢拉来且未改过」的；每个被拉技能带 `.magpie-pulled` 标记。

### 5. Router 模式（新版才有）
`magpie library skill router on` 给每个 agent 一个 `magpie-skills` 索引技能，agent 需要时才读具体技能——解决「几百个技能撑爆技能索引」的问题。Magpie 0.1.6996 支持，0.1.17xx/0.1.18xx 不支持。

### 6. 坑：keep-own 会清空该技能的 agent 勾选
agent 自己目录里已有同名技能时，`magpie library skill agents <name> <agents>` 会报 “Hermes Agent already has a skill of its own”，并提示二选一：`use-library`（用库的，把 agent 自有的挪到一边）或 `keep-own`（留 agent 自有的）。
**实测：在 0.1.1734 上执行 `keep-own <name> hermes` 会把该技能的整个 agents 列表清空**（`magpie library` 里显示 “no agent”），其他 agent 一起失去这个技能。正确顺序：先 `keep-own` 解决冲突，**再重新 `magpie library skill agents <name> <其余 agents>` 补回勾选**，最后用 `magpie library` 逐条核对。改完必须 `magpie library sync`。

## 各机 Magpie 现状（2026-12-29 实测）

机位注意：ssh 里 socket 别名容易搞反。**3090 = 1data-gpu-dev = 114.80.200.54（hostname `1data`）**；**3090_2 = 10.10.128.240（hostname `ai-gpu-trainer-02`）**。

| 机器 | magpie 版本 | 形态 | library.json |
|---|---|---|---|
| Mac | 0.1.6996（app） | App 常驻，监听 *:3425（lan 共享开） | 有（MCP 6 个 + skills 若干） |
| a100 | 0.1.7964（`~/.local/bin/magpie`） | `magpie serve`，127.0.0.1:3425（systemd user，开机自启） | 无 |
| 3090_2 | 0.1.7964 | `magpie serve`，127.0.0.1:3425（systemd user） | 有（collie-walky-talky） |
| 3090 | 0.1.7964 | **daemon 已 stop + disable**；只用 CLI 管技能 | 有（74 个技能，本机库） |

### 3090：不需要本地网关
3090 的 agent 通过 **ssh RemoteForward 13425 → Mac 3425** 直接用 Mac 的网关（`~/.ssh/config` 里 `RemoteForward 13425 localhost:3425`；frp 也有一条 magpie 代理 remotePort 13425）。所以 3090 本地 `magpie serve` 是多余的，已 `systemctl --user stop/disable magpie`，本地 3425 不再监听。

- **agent 指向 13425**：3090 的 `~/.hermes/config.yaml` 里 `providers.magpie.base_url: http://127.0.0.1:13425/v1`、`model.default: group/sonnet-family`（**去掉 `remote-magpie/` 前缀**，因为 13425 就是 Mac 网关本身，模型 id 就是 `group/...`、`auto/...`）；`~/.config/opencode/opencode.jsonc` 里 `provider.magpie.options.baseURL` 同样改 13425、模型 key `remote-magpie/...` → 去掉前缀。改前留 `*.bak.13425-<ts>`。
- **CLI 仍可用**：`magpie library ...` 纯读/写本地文件，daemon 停着也能 `library`、`library skill agents/keep-own/use-library/take-over`、`library sync`（实测）。
- 停 daemon 后验证：`systemctl --user is-active magpie` = inactive、`ss -ltn | grep :3425` 为空、`curl http://127.0.0.1:13425/v1/models` = 200、`hermes skills list` 正常。

### 坑：magpie 会把 agent 自己的技能副本挪到备份目录
用 `magpie library skill agents <name> ... hermes` 写入时，若 hermes 已有同名自有技能，magpie 会把 **hermes 的那份移进 `~/.config/magpie/backups/<ts>/hermes/skills/<name>/`**（不是复制），hermes 的 `~/.hermes/skills/<name>` 就消失了。3090 上实测丢了 25 个（含 `debug-issue`、`hard-problem-playbook`、`gitlab-glab-login` 等）。
恢复：从 `~/.config/magpie/backups/*/hermes/skills/<name>/` 取最新一份拷回 `~/.hermes/skills/<原名路径>`（含嵌套分类目录，如 `devops/aliyun-oss-cli`、`software-development/github`）；若目标处是 symlink 先 unlink。脚本见 `scripts/restore-hermes-skills.py`。
3090 实测丢的 25 个已全部从备份恢复（备份里有 20 条路径）。当时另列的 8 个（aliyun-oss-cli、aliyun-ram-password-auth、docjev-local、dvc-artifact-sync、feiliks-pocr-release、mlflow-model-release、project-docs-archive、github）**不是 3090 的**：那是首轮盘点把 3090/3090_2 标反造成的假阳性，它们一直在 3090_2（10.10.128.240 / ai-gpu-trainer-02）上完好无损，无需找回。

### 升级 magpie（三台远端）
- 自带 `magpie update`（0.1.7964/0.1.7969）。a100、3090_2 直连或走 `--proxy http://127.0.0.1:29808` 可用；3090 无代理且下载慢 → 在 Mac 下载 `https://github.com/yetone/magpie-releases/releases/download/vX/magpie-cli-linux-amd64`（约 131MB）→ rsync 传（`--append-verify` 可续传）→ `install -m 0755` 覆盖 `~/.local/bin/magpie`（旧版留 `.bak-<ver>`）→ `systemctl --user restart magpie`。
- 升级后**必须重启 daemon**（`magpie serve` 还在跑旧二进制），再核对 `magpie --version`。
- 3090 根分区 98% 满（1.8T 用了 1.7T，剩 38G），传大文件前先清。

## 本机现状

- Magpie 0.1.6996（/Applications/magpie.app），网关 127.0.0.1:3425。
- RTK 1.4.0 已装：`/opt/homebrew/bin/rtk`（Homebrew bottle）。Library 里各 agent 的 RTK 均为 off（截至安装时）。
- `magpie library rtk install` 自带 5 分钟超时，网络慢时会被打断；见 `references/rtk.md` 的安装章节。

## 文档

- https://usemagpie.ai/docs/library（七个标签、写入位置表、备份与重写）
- https://deepwiki.com/yetone/magpie（源码级说明，RTK 见 6.3）
