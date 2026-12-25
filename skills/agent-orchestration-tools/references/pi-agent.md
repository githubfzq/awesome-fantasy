# Pi agent 会话恢复与接替

## 定位与查看 paseo 中的 Pi 会话

- `paseo ls --all --json`：默认排除 archived/background，查全量必须加 `--all`；provider 字段形如 `pi/<provider 组>/<模型>`。
- `paseo inspect <id> --json`：看 cwd、模型、状态与 token 用量；`paseo logs <id>` 看工具调用时间线，最后的 System Error 即中断原因。
- **`paseo attach <id>` 只是输出流**（回放 timeline 后显示 Attached，不接受对话输入）。要交互对话用 `paseo send <id> "<消息>"`，或按下节恢复真正的 Pi TUI。Ctrl+C 可退出 attach。

## 用 pi --session 恢复真正的交互 TUI

1. Pi 的底层会话文件在 `~/.pi/agent/sessions/<cwd 转义目录>/<时间戳>_<uuid>.jsonl`（cwd 里 `/` 转为 `-`，如 `--home-reese-projects-idp2-llm-finetune--`）。paseo 的 Pi agent 也是写这里的文件，目录名对应 paseo 记录的 cwd。
2. 在该 cwd 下运行 `pi --session <uuid>`（支持前缀）即恢复完整历史并进入交互 TUI；`pi -c` 继续最近一次，`pi -r` 交互选择。
3. 脱离 paseo daemon：后续对话写回同一 jsonl，但 paseo 侧 agent 状态不更新，需要向用户说明这一点。
4. 原模型不可用时 pi 会警告 `Could not restore model ... Using <回退模型>` 并自动回退；要指定模型用 `pi --model <provider/id>` 显式恢复。
5. TUI 里 Ctrl+D 退出并打印 `To resume this session: pi --session <id>`，记住这个 id 便于下次恢复。

## 额度耗尽时的跨模型接替（ce-handoff + herdr）

模型报 429/quota reached 且任务未完时，标准接替流程：

1. **先核实真实进度，不假设**：解析原会话 jsonl，提取全部 user 消息（用户拍板的决策）、最近 assistant 文本、以及 write/edit 工具调用清单。文档是否落盘以 write 调用 + 文件系统为准——agent 可能一直在读参考文档而从未写盘。
2. 按 ce-handoff 技能（~/.agents/skills/ce-handoff/SKILL.md）创建交接文档到 managed store（`/tmp/compound-engineering-<uid>/ce-handoff/<repo>-<root sha>/<topic>.md`，O_EXCL 独占创建、0600）。frontmatter 的 `resume_focus` 写下一步任务；正文写清「已完成不要重做」「用户已拍板无需再确认的决策」「待解决问题清单」「原会话 jsonl 出处」。
3. herdr 分屏（`herdr pane split <源 pane> --direction down --cwd <项目目录> --no-focus`），在新 pane 启动 `pi --model <新模型>`。
4. 发送 `/ce-handoff resume <path> 恢复后按 resume_focus 直接继续，范围用户已拍板无需再确认`。**多行文本会进粘贴模式停在输入框，必须补 `herdr pane send-keys <pane> enter` 才提交**；出现 Working 与 token 流量才算接替成功。

## 模型选型

- `pi --list-models <关键词>` 查确切 provider/模型 id 及上下文/thinking 能力，不要凭记忆拼 id。
- **同名模型在不同 provider 组是不同额度池**：如 qwen4-max 同时存在于 qwen-cn、qwen-token-plan、auto 组。某组额度用完，换组即恢复，不必换模型。
- agy-cli 组（gemini 系）走 agy bridge，额度耗尽报 `429 Antigravity quota reached` 并给出重置时间。

## TUI 显示控制

- Ctrl+T 折叠/展开思考块；Ctrl+O 折叠/展开工具输出。
- 持久隐藏思考块：`~/.pi/agent/settings.json` 加 `"hideThinkingBlock": true`（项目级 `.pi/settings.json` 可覆盖），重启生效。
- `--thinking off` / Shift+Tab 切到 off 是**关闭思考本身**，影响回答质量，不只是隐藏显示。
