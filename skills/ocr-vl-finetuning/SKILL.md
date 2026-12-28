---
name: ocr-vl-finetuning
description: Use when 微调或调研 VL OCR 模型（PaddleOCR-VL 等）：数据格式、评测指标、数据量与官方依据。
version: 1.0.0
category: mlops
metadata:
  hermes:
    tags: [mlops, ocr, fine-tuning, paddleocr]
---

# VL OCR 模型微调（PaddleOCR-VL 为主实例）

## When to Use

- 调研/实施 VL OCR 微调（文字识别、表格、公式、图表任一任务）
- 构造 OCR SFT/DPO 数据集、选择评测指标、估算数据量
- 在 paddleformer 仓库扩展 OCR 文字识别训练/评测通道（现有通道只覆盖表格）

## 核心结论（官方文档已抓取核实，摘录见 references/paddleocr-vl-official-docs.md）

### 官方微调入口
- PaddleOCR.ai FAQ：微调不内置于 PaddleOCR，推荐 **ERNIEKit 套件**做 SFT。
- PaddleFormers `paddleformers-cli train` 是等价通道（paddleformer 仓库即基于其 best_practices 教程改造）。两处文档要交叉看。

### 数据格式（二选一，内容同构）
1. **PaddleFormers `messages`**（paddleformer 仓 `table_human` 现用）：`messages` + `images` key，文本内 `<image>` 占位。prompt 按任务：`OCR:`（文字，最通用）/ `Table Recognition:` / `Formula Recognition:` / `Chart Recognition:`。
2. **ERNIEKit `text_info`/`image_info`**：`text`+`tag`（`mask`=Query 不计 loss，`no_mask`=Response 计 loss，二者必须交替出现）；`image_url`+`matched_text_index`（默认 0 = 图像置于第一段文本前）。每样本一行 JSON。

### 输出格式按任务
表格=**OTSL**；公式=**LaTeX**；图表=**Markdown**；纯文字识别=纯文本（含换行）。

### 评测指标
- 通用文字识别：**归一化 Levenshtein 编辑距离（NED），Lower is better**；官方 `eval.py` 用 `paddle.distributed.launch` 多卡推理 + `Levenshtein` 库算均值。
- 表格：TEDS（OTSL→HTML 树编辑，APTED）。
- 官方 Bengali 基线：NED 0.8214（原版）→ 0.0065（full）/ 0.0064（LoRA），2 epochs 即收敛。

### 数据量锚点
官方唯一给规模的文字识别 demo：**训练 29,605 条 / 测试 395 条**，`num_train_epochs=2`，LoRA 20G 显存 1h46m @A800-80G。
→ 语言/场景级文字识别 2–3 万条起步；表格结构化可小得多（本仓 table_human 仅 3863+100，因输出是结构 token 而非长文本）。

## Pitfalls

- **指标方向相反**：官方 Avg. NED 是编辑距离（越低越好）；paddleformer 仓 `paddleformer/evaluation/teds_metrics.py` 的 `normalized_edit_similarity` 是 `1 − dist/max_len` 相似度（越高越好）——两者互为补数，搬用官方阈值时先换算。
- **TEDS 不能复用于纯文字识别**：表格评测依赖 OTSL→HTML 树解析；OCR 文字识别需要独立纯文本 NED 通道（官方是独立 eval.py，非训练内 eval）。
- PaddleOCR.ai FAQ 曾写"暂不支持微调"，实际入口在 ERNIEKit / PaddleFormers——别被单页 FAQ 误导。
- 落盘文档用中文（AGENTS.md 约定），schema 枚举与代码标识符保持英文。

## References

- `references/paddleocr-vl-official-docs.md` — 官方文档摘录与链接、数据集直链、训练超参、评测逻辑、本环境检索技巧（代理 + GitHub raw 兜底）。
