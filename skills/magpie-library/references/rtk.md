# RTK 集成细则

RTK = rtk-ai.app 的 CLI。原理：agent 跑 shell 命令前，hook 把命令改写成 `rtk <cmd>`，rtk 执行并只回给模型需要的那部分输出。

## 机制要点（源码 internal/library/rtk.go）

- magpie 打开某 agent 的 RTK 时跑 `rtk init -g [flags] [--auto-patch]`，hook 由 **rtk 自己的安装器**写入，magpie 不手写 hook。
- rtk 的安装器只认 Claude Code / OpenCode / Cursor，其余 agent（Codex、Gemini、Copilot、Droid、Hermes、Pi、omp、Antigravity CLI）magpie 自己检查 agent 配置文件里有没有 hook 标记来判断状态。
- 每个 agent 的 hook 落点：Claude `~/.claude/settings.json` + `CLAUDE.md` + `RTK.md`；Codex `~/.codex/hooks.json`；Gemini `~/.gemini/settings.json` + `hooks/rtk-hook-gemini.sh`；Cursor `~/.cursor/hooks.json`；Copilot `~/.copilot/hooks/rtk-rewrite.json`；Hermes `~/.hermes/plugins/rtk-rewrite/`（plugin.yaml + `__init__.py`，并在 config.yaml 的 plugins.enabled 里加 `- rtk-rewrite`）；Pi/omp `~/.pi/agent/extensions/rtk.ts`；Antigravity CLI `~/.gemini/config/plugins/rtk/`。
- **状态不入 library.json**，每台机器各自读各自文件得出 → 天然不跨机同步。
- 关闭时 magpie 只回收自己那部分（按 hook 标记精确删除），即使 rtk 二进制已被卸载也能关掉。
- rtk 无 hook 的 agent：DeepSeek Harness（hook 只能 allow/deny 不能改写）、Grok Build/App、Qoder/Kimi Code（hooks 不支持改写）、Cline（仅写项目级指令）。
- Hermes 专属：rtk ≥0.51 才认 Hermes，且只认 `$HERMES_HOME` / `~/.hermes`，magpie 跑安装器时显式传 `HERMES_HOME=<agent dir>`。

## 安装（macOS）

1. 先看有没有 bottle：`brew info rtk` → 输出含 `(bottled)` 才是秒级安装；否则 brew 会从源码编译 Rust+LLVM+Python，几小时。
2. **`magpie library rtk install` 自带 5 分钟硬超时**，brew 下载慢时会被打断并留下半装状态。稳妥做法是自己装：
   ```bash
   brew install rtk        # 前台 600s 也可能不够，用后台跑
   ```
   前台终端超时被杀会中断 brew；用 `terminal(background=true)` 跑并等它结束，成功后 `/opt/homebrew/bin/rtk` 就位，magpie 下次读状态自然能认出。
3. 验证：`rtk --version` 与 `magpie library rtk`（应显示版本、路径、每个 agent 的 on/off）。

## 启用与排障

```bash
magpie library rtk on hermes
magpie library rtk path        # 确保 rtk 在 agent 启动时的 PATH 上
```

- hook 是**按名调用 rtk** 的，只认 agent 自己的 PATH。rtk 不在 PATH → hook 静默失败（Claude Code 报 non-blocking hook 错误，Pi 报 "rtk binary not found in PATH"），magpie 仍显示「已开启」。装完先跑 `magpie library rtk path`，再重启 agent 与其终端。
- `magpie library rtk on` 会先备份被改的文件（`~/.config/magpie/backups/`），并提示需要重启哪些 agent。
- 统计省了多少 token 来自 `rtk gain`（本机该用户所有经 rtk 跑过的命令），Claude Code/Codex 等 agent 的统计合并显示。
