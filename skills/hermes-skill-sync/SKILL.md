---
name: hermes-skill-sync
description: 跨机器同步 Hermes 技能时使用：个人通用→GitHub，公司级→GitLab，先盘点分类经确认再推。
---

# Hermes 技能跨机器同步流程

用户的多机同步流程（2026-12-28 定案）：梳理机器上的 Hermes 技能 → 分「个人通用」与「公司级个人」两类分别同步到**新建分支**（不同机器合到**同一个分支**）→ 合并 GitHub/GitLab 代码 → 把合并结果按需分发回各机器。

## 1. 盘点本机技能

- `find ~/.hermes/skills -name SKILL.md`；排除 `.archive/`；嵌套子技能（如 `openclaw-imports/agency-agents-openclaw/orchestrator`）只取最浅祖先技能目录。
- 仓库是**扁平结构**（`skills/<name>/`），同名技能只能存一个（先例：`obsidian` 重名，推 note-taking 原生版、跳过 openclaw-imports 导入版）。
- **多机盘点**：先把各机技能列表（含 md5）抓到本地再比对，不要靠肉眼。每台的命令：
  ```bash
  find ~/.hermes/skills -name SKILL.md -not -path "*/.archive/*" | sed 's|^\./||;s|/SKILL.md$||' | sort
  ```
  远端登录方式见技能 `network-topology`（认证被拒时用 mux socket 复用）。**远端默认 shell 可能是 fish**：内联 bash 循环、`VAR=... cmd` 赋值都会语法报错——写成 .sh 文件 scp 过去再 bash 跑。

## 2. 甄别 Hermes 自带技能（不同步）

Hermes 随安装携带的技能不算用户生成，**必须排除**。判定来源（以本机 `~/.hermes/hermes-agent/` 为准，逐个比对名称）：

- `skills/`（bundled，44 个）
- `optional-skills/`（可选自带，约 140 个）
- `plugins/*/SKILL.md` 及其他位置的 SKILL.md（排除 `tests/`）

教训：只查 bundled 会漏掉 optional-skills（minecraft-modpack-server、pokemon-player、godmode、pixel-art、baoyu-comic 等都在其中），用户会纠正。

## 3. 分类（必须先列清单经用户同意再推送）

- **公司级**：内容围绕公司平台（关键词：1datatech / daxllm / aillmp / idp / paddlex / wecom / ocr_serving）。仅正文提到公司机器 SSH 别名或 IP（如 `1data-a100`、36.138.252.230）的个人基础设施技能仍算个人级（仓库已有先例），但要在清单里向用户点名披露。
- **个人通用**：其余全部。
- 清单按类别分组列出新增/更新/跳过，用 clarify 征得同意后执行。

## 4. 推送前检查

- 凭据扫描：`sk-`、`ghp_`、AKIA、`password=`、`api_key=` 等模式；`{{...}}` 占位符/示例值（your_api_key_here、sk-xxx）不算泄漏。
- 运行时产物（progress.json、*.log、test_articles 等）检查内容无害后再带，有隐私就剔除。

## 5. 目标仓库与分支约定

- **个人通用 → GitHub** `git@github.com:githubfzq/awesome-fantasy.git`（Mac 本地 `~/Public/Projects/awesome-fantasy-skills`，remote 名是 `github` 不是 origin）：分支 `feat/update-hermes-skills-YYYYMMDD`。**仓库无 README，不用更新表格**。
- **公司级 → GitLab** `git@git.1datatech.cn:reese.fan/skills.git`（Mac 本地 `~/Public/Projects/skills-1datatech`，技能在仓库根目录扁平存放）：分支 `feat/add-hermes-skills-YYYYMMDD`。**须同步更新 README 技能表 + 「给 Agent 的约定」段落**。
- 分支日期 = 该轮同步发起日；所有机器推到同一分支，先后提交叠加。
- **更新既有技能 = 文件覆盖合并**：本地文件覆盖同名文件，**保留远端独有文件**（尤其 reference/），不删远端多出的内容。
- 各机器应有技能来源标注（提交信息注明来源机器）。

## 收尾与分发（2026-12-28 完成一轮）

1. **合并**：GitHub `gh pr create --base main` → `gh pr merge --merge`（main → merge commit）；GitLab master 未受保护，可本地 `git checkout master && git merge --no-ff origin/feat/... && git push origin master` 直接合。
2. **分发克隆**：每台机器保留两个仓库克隆并更新到合并态——Mac `~/Public/Projects/{awesome-fantasy-skills,skills-1datatech}`；A100 `~/projects/{awesome-fantasy-skills,skills}`；3090 `~/skill-repos/{awesome-fantasy-skills,skills}`（~/projects 是 root 属主不可写）；3090_2 `/data/workspace/reese/projects/{awesome-fantasy-hermes-skills,skills}`。
3. **集成策略（用户 2026-12-28 定）**：GitLab 公司级技能（27 个）全机器安装到 `~/.hermes/skills/<name>`（已存在则跳过）；个人通用 553 个不自动装（全装会爆技能索引），后续点名再装。
4. 安装用脚本文件 scp 后执行（`bash /tmp/install_gl_skills.sh <repo> <names...>`）——直接 `ssh host 'bash -lc "...for n in ...; do ... $n ..."'` 在 fish 登录 shell 机器上 `$n` 会被 fish 吃空，循环静默不执行。**fish 下内联 bash 循环直接语法报错**（`for p in ...; do ... done` → “Missing end to balance this for loop”），`VAR=... cmd` 赋值也报 “Unsupported use of '='”：一律写 .sh 文件 scp 过去再 bash 跑。
5. 验证：scp `verify_gl_skills.sh` 逐台确认无 MISSING。
6. 盘点/验证时远端 Hermes CLI 入口各不相同，先探明：`~/.local/bin/hermes`（3090_2）、`~/.hermes/hermes-agent/.hermes/bin/hermes`（3090）、`python3 ~/.hermes/hermes-agent/cli.py`（a100，需 venv 依赖，裸 system python 常缺 rich）。

## 现状盘点（2026-12-29 实测，四机）

技能目录 `~/.hermes/skills`（不含 .archive）：

| 机器 | 技能数 | 独有 | 备注 |
|---|---|---|---|
| Mac | 145 | 95 | openclaw-imports 44 + devops 28 + 扁平 28 |
| a100 | 118 | 14 | 扁平 60 为主 |
| 3090 | 161 | 33 | 扁平 69 + productivity 17 + creative 16 |
| 3090_2 | 135 | 11 | 扁平 66 为主 |

**机位纠正**：首轮盘点把 3090 / 3090_2 两台的数字写反了。真实对应：**3090 = 1data-gpu-dev = 114.80.200.54（hostname `1data`，~/skill-repos 克隆）**，**3090_2 = 10.10.128.240（hostname `ai-gpu-trainer-02`，/data/workspace/reese/projects 克隆）**。上表已按此改正；旧数据文件里的 3090/3090_2 标签是反的。

并集 287；四机共有 32，其中 **10 个内容不同**（hermes-agent、daxllm-ab-service-eval、email-inbox-triage、document-to-action-items、meeting-action-items、product-price-monitor、weekly-review-planning、competitor-news-monitor、grounded-citations、systematic-debugging）——同技能名内容漂移，需定向收敛。

- **公司级 27 个技能四机全齐**（GitLab 仓库 28 个目录含 .git），无缺失。
- 同名不同目录并存（仓库扁平 vs 本机分类嵌套）：a100 3 个、3090 8 个、3090_2 4 个、Mac 1 个（obsidian）。Hermes 同层同名会遮蔽，是实际隐患。
- 自带技能分布不均：Mac bundled 44 + optional 141；a100 44+149；3090 82+117；3090_2 58+152。远端把大量自带/可选技能**安装进了** `~/.hermes/skills`（Mac 没有），所以远端技能数虚高。
- 内容漂移与嵌套并存说明：**skill 同步只做了「文件拷过去」，没做「版本收敛」**。

## 与 Magpie 聚合的衔接（每机自治）

**用户定调：技能在各自的机器上维护，各自机器上有各自的 magpie 程序**——不设中枢机。跨机内容一致性仍由这两个 git 仓库负责；Magpie 只负责「本机 library → 本机各 agent」这一段。建库配方见技能 `magpie-library`（其 `references/per-machine-library.md` 与 `scripts/seed-library.py`）。

四机 `~/.hermes/config.yaml` 已全部加入：
```yaml
skills:
  external_dirs:
    - ~/.agents/skills
```
作用：Magpie 往 `~/.agents/skills` 投放的技能，Hermes 直接当外部技能源读到（详见技能 `magpie-library`）。验证：a100 118→145、3090 出现 Source=external 条目、3090_2 的 ce-* 系列被读到。

配套待办：
1. ~~各机 magpie 升级~~ —— 2026-12-29 已全部升到 **0.1.7964**（a100/3090_2 用自带 `magpie update`，3090 从 Mac 传二进制 install），daemon 已重启。
2. ~~3090 建库~~ —— 2026-12-29 已在 3090 建成本机 library（74 个：公司级 27 + 通用 47），tick 给 claude/codex/opencode/hermes。
3. 3090 的 magpie daemon 已停用（网关走 ssh RemoteForward 13425 → Mac 3425）；其余两台仍跑本地网关。
4. 剩下：a100 / 3090_2 各自建本机 library（同一配方）；10 个漂移技能 + 8 处同名嵌套目录先在 GitHub/GitLab 仓库定版再向各机收敛。

## 环境注意

- Mac：GitHub SSH 走 443（ssh.github.com:443，已配置）；公司 GitLab SSH 直连正常（有 post-quantum 警告属正常）。
- A100：github.com 走 127.0.0.1:20808 代理会 CONNECT 中断，gh-proxy 改写不可用，**必须走 SSH**。
- 3090（1data-gpu-dev）：github.com DNS 直接解析失败、无 ncat/socat；用 gost HTTP 代理 localhost:29808 + `~/.local/bin/gh-tunnel.py`（python CONNECT 隧道，作 ProxyCommand）写入 ~/.ssh/config 后 GitHub SSH 可用。agent 临时 config 里的 `nc -X connect` 不工作（OpenBSD nc 无此语义）。
- 各机器 skill 标签页里的 Hermes agent 可代跑盘点与上传（herdr --machine <m> pane read 看结果）。
- 3090 上 hermes --tui 曾起不来：node v24.14.0 在 nvm 但 PATH 里 x-cmd 的 npm 10.9.2 抢先（EBADENGINE）；pane 内 `export PATH="$HOME/.nvm/versions/node/v24.14.0/bin:$HOME/.local/bin:$PATH"` 后启动。

## 当前进度（2026-12-28）

- A100：GH `1d542e0`（8 新增 + 9 更新）、GL `5060cf8`（15 新增）✅
- 3090_2：GH 12-19 三提交、GL `a078e3e`（3 个公司技能）✅
- Mac：GH `91240ed`（71 新增 + 6 更新，排除 29 个自带）、GL `e4163e3`（aillmp-daxllm-serving）✅
- 3090：GH `1218abd`（8 新增 + 既有技能内网信息脱敏）、GL `2d4f84a`（mlflow-registry-model-pull）✅
- **合并**：GH main `960ff8b`（PR #7）、GL master `6cb2f31` ✅
- **分发**：4 台机器两仓库克隆均更新到合并态 ✅
- **集成**：27 个公司级技能 4 台机器全部安装验证 ✅；个人通用 579 个未装，后续按需点名。2026-12-28 用户点名「高通用」17 个已装到 A100/3090/3090_2（herdr、github-pr-workflow、github-auth、mcp-servers、magpie-cli、hard-problem-playbook、writing-plans、plan、debug-issue、explore-codebase、refactor-safely、review-changes、gpu-stuck-reset-recovery、docker-registry-pull-resilience、release-branch-feature-porting、repo-activity-audit、technical-workflow-doc）；注意 plan/github-pr-workflow 等在部分机器与嵌套类别目录同名并存（仓库扁平 vs 本机分类嵌套）。