# 每机自治的 Magpie Library 建库配方

前提：技能在各自机器上维护，各机有自己的 magpie 程序；本机 git 克隆（GitHub 个人库 / GitLab 公司库）是内容来源。

## 每台机器上的标准动作

1. **确认本机 magpie 能力**：`magpie library skill --help | grep -oE "magpie library skill [a-z-]+" | sort -u`。
   - 有 `take-over` / `router` / `where` / `auto-update` → 新版（≥0.1.6996），可用完整流程。
   - 只有 `agents` / `how` / `keep-own` / `rm` / `update` / `use-library` → 旧版，只能「手建 library + 勾 agent + 解冲突」，没有 router 就别指望几百个技能不爆索引。
2. **确认本机内容源**：本机两个仓库克隆的路径（Mac `~/Public/Projects/{awesome-fantasy-skills,skills-1datatech}`；A100 `~/projects/{awesome-fantasy-skills,skills}`；3090 `~/skill-repos/{...}`；3090_2 `/data/workspace/reese/projects/{awesome-fantasy-hermes-skills,skills}`）。
3. **建库**：把选定的技能目录复制进 `~/.config/magpie/library/skills/<name>`，在 `library.json` 的 `skills[]` 里加 `{"name": ..., "agents": [...]}`（改前备份 `library.json.bak.<ts>`）。
   - `scripts/seed-library.py` 可直接做这步（自动在本机候选源里找技能、复制、改 json、逐个 `magpie library skill agents`）。
4. **勾 agent**：`magpie library skill agents <name> hermes,claude,codex,opencode`。
   - agent 自己目录里已有同名技能 → 报冲突，用 `use-library` 或 `keep-own` 二选一。
   - **keep-own 会清空整个 agents 列表**（旧版实测），解完冲突必须重新补勾其他 agent。
5. **同步 + 核对**：`magpie library sync`，然后 `magpie library` 逐条看 Skills 段是否都带 agent。
6. **让 Hermes 读到**：在 `~/.hermes/config.yaml` 加
   ```yaml
   skills:
     external_dirs:
       - ~/.agents/skills
   ```
   （改前备份 `config.yaml.bak.external-dirs-<ts>`）。Magpie 往 `~/.agents/skills` 投放的技能，Hermes 会当外部技能源读到（进索引、skills_list、skill_view、斜杠命令），优先级低于本地 `~/.hermes/skills`。
7. **验证**：`hermes skills list` 里 Source=external 的条目应出现；技能总数应上升。

## 跨机内容一致性

Magpie 不管这件事——靠 git：各机把自己的库推到 GitHub（个人通用）/ GitLab（公司级）分支，合并后再按需分发回各机。Magpie 只负责「本机 library → 本机各 agent」这一段。

## 选集经验

- GitHub 个人库 553 个里约 378 个是 `mm-*` 心理模型类，默认不装；建议默认装「公司级 27 + 通用精选 ~50」，其余点名再装。
- 全装会爆技能索引；新版 magpie 可开 `magpie library skill router on` 用单个 `magpie-skills` 索引技能代理，旧版无解，只能靠选集控制规模。

## 远程机执行注意

- 远端默认登录 shell 可能是 fish：**内联 bash 循环会被 fish 语法报错**（`for p in ...; do ... done` 直接报 “Missing end to balance this for loop”）。一律 scp 脚本文件再 `bash /tmp/x.sh`。
- 同理 `MG=$HOME/.local/bin/magpie` 这类赋值在 fish 下报 “Unsupported use of '='”，脚本里一律用 `bash -c "..."` 包裹或写进 .sh 文件。
- 远端 magpie 可能没进 PATH，用 `$HOME/.local/bin/magpie`。
- 远端 Hermes CLI 入口各不相同，先探明再跑：`~/.local/bin/hermes`、`~/.hermes/hermes-agent/.hermes/bin/hermes`、或 `python3 ~/.hermes/hermes-agent/cli.py`（后者需 venv 里的 rich 等依赖，裸 system python 常缺）。
