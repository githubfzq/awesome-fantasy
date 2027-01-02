# llmfit 参考：TUI 操作、下载管理与常用命令

项目主页：`https://github.com/AlexsJones/llmfit`（Homebrew core 公式名 `llmfit`）。文档在仓库 `docs/tui.md`、`docs/providers.md`、`docs/cli.md`。

## TUI 常用按键

| 键 | 作用 |
|---|---|
| `/` | 进入搜索（按名称、provider、参数量、用途部分匹配），`Esc` 清除/返回 |
| `d` | 下载选中模型（多个 provider 可用时弹出 provider 选择框） |
| `D` | 打开 Download Manager：Active Download / Config（GGUF 目录）/ History |
| `r` | 从各 runtime provider 刷新已安装模型列表 |
| `f` | 循环 Fit 过滤（All / Runnable / Trade-off / Perfect / Good / Marginal） |
| `a` | 循环可用性过滤（All / GGUF Avail / Installed） |
| `i` | 切换「已安装优先」排序 |
| `R` / `P` | 按推理运行时（llama.cpp/MLX/vLLM）/ 按 provider 过滤 |
| `S` | 硬件模拟（临时改 RAM/VRAM/CPU 核数评估其他配置） |
| `Enter` | 展开选中模型的详情视图 |
| `q` | 退出 |

### Download Manager（`D`）细节
- `Tab` / `Shift-Tab` 在 Active → Config → History 之间切换焦点。
- Config 区聚焦时按 `e` 编辑 GGUF 模型目录，`Enter` 确认，跨会话持久保存。
- History 区按 `j`/`k` 选择记录，`x` 后 `y` 确认删除：失败记录仅从列表移除，成功记录会调用对应 provider 删除模型（支持 Ollama 和 llama.cpp）。

## CLI 下载与运行（llama.cpp 路径）

```bash
llmfit hf-search <query>                          # 搜 HF 上兼容的 GGUF
llmfit download <repo或关键词> --list              # 只列出可选 GGUF 量化文件
llmfit download <repo> --quant Q4_K_M             # 指定量化下载到默认模型缓存目录
llmfit download <repo> --output-dir /path/to/dir  # 自定义下载目录
llmfit run <model>                                # 用 llama-cli / llama-server 运行已下载 GGUF
```

## Provider 相关环境变量

- `OLLAMA_HOST`（默认 `http://localhost:11434`）：指向远程 Ollama 时 pull 发生在远端。
- `LMSTUDIO_HOST`（默认 `http://127.0.0.1:1234`）、`LMSTUDIO_API_KEY`（LM Studio 开启 Require API Key 时需要）。
- `DOCKER_MODEL_RUNNER_HOST`（默认 `http://localhost:12434`）。
- `LLAMA_CPP_PATH`：llama.cpp 二进制所在目录（非标准安装位置时用）。
- `HF_TOKEN` / `HF_HOME`：HuggingFace 认证与缓存根目录。
- llmfit 自身配置与缓存：`~/.config/llmfit/`（如 `theme`、bench 缓存）、`~/.cache/llmfit/`（GGUF 模型等）。

## 其他实用子命令

- `llmfit doctor`：硬件检测诊断报告（排查检测不到 GPU/显存时用）。
- `llmfit plan`：给定模型配置反推所需硬件。
- `llmfit diff`：模型横向对比。
- `llmfit bench`：对已安装/运行中的 provider 实测 tok/s 与 TTFT（区分真实测速与估算值）。
- 直接运行不带子命令的 `llmfit` 默认进 TUI，并会自动在后台启动 Web dashboard（默认 `0.0.0.0:8787`）；不想启动加 `--no-dashboard`。
