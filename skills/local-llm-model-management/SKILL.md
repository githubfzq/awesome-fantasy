---
name: local-llm-model-management
description: Use for llmfit hardware fit and local model storage paths.
agent_created: true
version: 1.0.0
metadata:
  hermes:
    tags: [llm, llmfit, ollama, lmstudio, llamacpp, mlx]
    related_skills: [homebrew-troubleshooting]
---

# 本地大模型硬件适配评估与模型存储位置排查

## When to Use

- 用户问「本机能跑哪些大模型 / 有没有装 whichllm 这类工具」，或要求用 llmfit 评估硬件适配。
- 用户问「在 llmfit 界面（或其他本地推理工具）里 pull / 下载的模型存在哪个目录」，或需要清理本地模型占用空间。

## 1. 判断「本机是否装了某类工具」

- 用户给出的名字（如 whichllm）可能不准或是同类代称：除了 `which -a <名字>`，还要查 `brew list --formula | tr ' ' '\n' | grep -iE 'llm|llama'`、`ls ~/.local/bin` 和 `/opt/homebrew/bin` 中的同类工具（如 **llmfit**：检测 RAM/CPU/GPU 并给模型打分的开源工具）。找到同类工具就直接说明「没有叫 X 的，但装了同类 Y」并实测运行，不要只回「未安装」。
- 本机常同时存在多个同名二进制（`~/.local/bin` 手工版 + `/opt/homebrew/bin` brew 版）。报告版本时**先跑 `which -a <cmd>` 和实际 `<cmd> --version`**，确认 PATH 里生效的是哪个版本；处理遮蔽与升级见技能 `homebrew-troubleshooting` 的 D 节。

## 2. 用 llmfit 评估本机可运行模型

```bash
llmfit system                 # 硬件摘要（CPU/RAM/GPU/Backend）
llmfit fit                    # 可运行模型表（含 Fit 等级、估算 tok/s、Mem%、Context）
llmfit info "<model>"         # 单模型显存/内存估算与运行模式
llmfit search <kw>            # 按关键词搜模型
llmfit fit --json             # 结构化输出供脚本处理
```

- **解读 Mem% 与可用内存**：`llmfit system` 的 `Available RAM` 是当前空闲内存而非物理上限；在统一内存（Apple Silicon）机器上解释结果时说明这一点，或用 `--memory <SIZE>` 覆盖显存/内存预算做对比。
- TUI/CLI 细节、环境变量、Download Manager 操作见 `references/llmfit.md`。

## 3. 回答「界面里 pull / 下载的模型存到哪了」

llmfit 自身不是统一下载器：TUI 按 `d` 后若有多个可用后端会弹 **provider 选择框**，**文件存到所选后端的目录**。回答前先探测本机哪个后端正在运行、自定义了哪些路径，再按表格给出确切路径：

```bash
nc -z -w 1 127.0.0.1 11434   # Ollama 是否在跑（默认端口）
nc -z -w 1 127.0.0.1 1234    # LM Studio 本地服务
nc -z -w 1 127.0.0.1 12434   # Docker Model Runner
ollama list                  # Ollama 已有模型（验证 pull 结果）
ps -E -o command $(pgrep -x ollama | head -1) | tr ' ' '\n' | grep -i OLLAMA   # 查 OLLAMA_MODELS / OLLAMA_HOST 覆盖
```

| Provider | 存放位置 | 注意事项 |
|---|---|---|
| **Ollama** | 默认 `~/.ollama/models`，若设了 `OLLAMA_MODELS` 则以环境变量为准 | 存的是 Ollama blobs/manifests 结构，不是原始 `.gguf` 文件名；pull 的是 Ollama 库 tag 映射（如 `qwen2.5-coder:14b`），不是 HF 原始 repo；可用 `ollama list` 验证 |
| **llama.cpp / GGUF** | llmfit 配置的 GGUF 目录，默认 `~/.cache/llmfit/models`（也可能是 `~/.cache/llama.cpp`） | TUI 按大写 `D`（Download Manager）→ Config 区查看当前生效目录，`e` 可修改并持久保存；CLI `llmfit download --output-dir <PATH>` 可指定目录 |
| **LM Studio** | `~/.lmstudio/models` | 走 LM Studio API 下载，要求 1234 端口服务已开启；模型名直接用 HF repo |
| **MLX** | HuggingFace 缓存 `~/.cache/huggingface/hub`（`models--mlx-community--*`） | MLX 拉的是 `mlx-community/*` 仓库而非原始发布方仓库；若设了 `HF_HOME` 则随 HF_HOME |
| **Docker Model Runner** | 由 `docker model pull` 管理（`ai/*` 命名） | 要求 Docker Desktop 开启 Model Runner（12434 端口） |

- **远程实例陷阱**：若环境里有 `OLLAMA_HOST`（非 127.0.0.1）或 `LMSTUDIO_HOST` 指向远端机器，模型实际下载在**那台远端机器**上，本机目录不会出现。排查存储位置时先看这些环境变量。
- 还没下载过时，`~/.cache/llmfit` 可能尚不存在，属正常现象，不要说成「配置丢失」。
