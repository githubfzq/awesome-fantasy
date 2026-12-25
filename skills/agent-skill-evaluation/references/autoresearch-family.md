# AutoResearch 系第三方 skill 调研（2026-11 实测）

## 三个候选本体

| 仓库 | 形态 | 核心机制 | 适合本机的部分 |
|---|---|---|---|
| karpathy/autoresearch | 不是 skill，是 nanochat 训练脚手架 | `program.md` + 可改的 `train.py`，固定 5 分钟训练预算，单一指标 `val_bpb`，git 提交即棘轮 | 只有「固定时间预算 + 单一机械指标 + keep/revert」这个思想可借；训练脚本本体不可直接用 |
| uditgoenka/autoresearch | Claude Code skill（14 子命令） | 裸 `/autoresearch` 分派 classic / orchestrator / wizard；orchestrator 用 `scripts/orchestrate.sh` 做确定性路由；fork-and-flush 解困；安全不变量（不自动 push/deploy） | classic 指标循环可用；子命令体系依赖 Claude Code 命令文件，Hermes 侧无对应 |
| wjgoarxiv/autoresearch-skill | 多平台 skill（Claude/Codex/OpenCode/Gemini） | `research.md` 为输入兼状态；机械评估器契约 `{"pass":bool,"score":number}`；`init_research.py` 脚手架；`autoresearch-loop.sh` 外部 CLI 循环；TSV 审计日志；三级卡死检测 | **最适合改造成 Hermes 本机版**：SKILL.md frontmatter 已是 name/description，可直接装 `~/.hermes/skills/<name>/SKILL.md`；评估器契约可直接对接 daxllm 的 `eval score` 产物 |

## 实测坑

- `scripts/autoresearch-loop.sh` 的 codex 分支用 `codex exec ... --full-auto`；本机 codex CLI 已移除该参数，会报 `unexpected argument '--full-auto'`。本机实际可用的是 `--dangerously-bypass-approvals-and-sandbox` 或 `-s workspace-write`。claude 不在 PATH；codex、opencode 在 PATH。脚本也不支持 hermes 驱动（本机 `hermes -z PROMPT` 是可用的 oneshot 入口，适合做替代驱动）。
- `init_research.py` 纯标准库，直接可跑。
- 仓库 `scripts/` 目录无网络请求、无 eval、无 child_process 越界调用，运行时安全。
- 作者自建对比文档已指出：机械评估器契约是它相对 uditgoenka 版本的核心差异 —— keep/revert 不靠模型自评。

## 适配 daxllm 的关键改造点

- 评估器直接读 `data/evaluation/score/<format>/<scene>/metrics.json`，聚合 `allFieldAccuracy` 为主指标，另取 `allBboxMeanIou` / `allBboxIou75Accuracy` / `itemsRowPartialCredit` 做观察项；输出单行 JSON 满足 `{"pass","score"}` 契约（score 越高越好）。原型见本机 `/home/reese/.hermes/cache/scratch/ar-demo/evaluate.py`。
- 基线快照 + `min_delta` + 场景级 guard（单场景跌幅超阈值即判失败）避免刷分与单场景塌陷。
- 循环必须跑在专用 worktree + `dvc exp` 记录，不能在主仓做 `git reset` 式回滚（违反项目 Git 提交边界与 worktree 产物隔离约定）。
- 每轮耗时不均匀：训练类改动一轮 ≈ 训练 15h（1383 步 / 3 epoch / 4 卡）+ merge + 五场景推理评测 ≈ 40 分钟；不训练的配置改动（格式、采样、guided decoding）一轮只要分钟级。固定预算要按最慢一轮设，或按「代理训练 + 全量复评」两段式。
- 评测集固定 1122 条（五场景），长循环必须用 `*_eval_sft.json`（每场景 32 条）做迭代内选型，最终用全量复评，否则等于在评测集上过拟合。
