# PaddleOCR-VL 官方文档摘录（2026-12 抓取核实）

## 依据文档链接

| 文档 | URL |
|---|---|
| PaddleFormers PaddleOCR-VL best_practices 教程 | https://github.com/PaddlePaddle/PaddleFormers/blob/main/examples/best_practices/PaddleOCR-VL/README.md |
| PaddleFormers 数据集格式说明 | https://github.com/PaddlePaddle/PaddleFormers/blob/main/docs/zh/dataset_format.md |
| ERNIEKit PaddleOCR-VL SFT 官方文档（中文） | https://github.com/PaddlePaddle/ERNIE/blob/main/docs/paddleocr_vl_sft_zh.md |
| PaddleOCR.ai PaddleOCR-VL 算法页（FAQ） | https://www.paddleocr.ai/latest/version3.x/algorithm/PaddleOCR-VL/PaddleOCR-VL.html |

## 数据格式原文要点

### ERNIEKit 格式（paddleocr_vl_sft_zh.md §3.2）
- 必需字段 `text_info`（每元素 `text` + `tag`）与 `image_info`（每元素 `image_url` + `matched_text_index`）。
- `tag`：`no_mask` 计入训练（Response）；`mask` 排除（Query）；mask/no_mask 必须交替出现。
- `matched_text_index=0` 默认：图像与第一段文本匹配、置于其前。
- 每样本一行 JSON，换行分隔。
- 特殊任务输出（§8.1）：表格=OTSL、公式=LaTeX、图表=Markdown。

文字识别样例（Bengali）：
```json
{
  "image_info": [{"matched_text_index": 0, "image_url": "https://...png"}],
  "text_info": [
    {"text": "OCR:", "tag": "mask"},
    {"text": "识别文本…", "tag": "no_mask"}
  ]
}
```

### PaddleFormers messages 格式（dataset_format.md §2.4）
- 多模态 = 纯文本 messages + `images`/`videos`/`audios` key（路径或 URL）+ 文本中 `<image>` 等占位符。
- demo 包：`https://paddleformers.bj.bcebos.com/datasets/release/v1.0/sft_vl_data_messages.tar.gz`（另有 erniekit 版）。

## prompt 约定（best_practices README）
- 文字识别 `"OCR:"`（最通用）；表格 `"Table Recognition"`；公式 `"Formula Recognition"`；图表 `"Chart Recognition"`；可自定义。
- `<image>` 占位符标记图片插入位置。

## 评测（best_practices README §6.2）
- 指标：归一化 Levenshtein 编辑距离（NED），除以 `max(len(A), len(B))`；**Lower is better**。
- 实现：`pip install Levenshtein`；`paddle.distributed.launch` 起多卡 `eval.py`，汇总 `Avg. NED: %.4f`。
- 基线（Bengali 测试集）：PaddleOCR-VL 0.8214 → SFT full 0.0065 / LoRA 0.0064。
- 单样本目测：`paddleocr doc_parser -i <img> --vl_rec_model_dir <sft产物>` 对照 GT。

## 数据量与训练量（ERNIEKit 文档）
- `D=29605` 训练样本（实测下载 `ocr_vl_sft-train_Bengali.jsonl` 恰 29605 行 / 22.6 MB）；测试集 395 行。
- `max_steps=926` ≈ (D×E)/(G×B×A)，E=2 epochs，B=8，A=8，G=1。
- 资源：全参 30G / 1h36m；LoRA 20G / 1h46m（A800-80G）。
- 数据直链：
  - 训练 `https://paddleformers.bj.bcebos.com/datasets/ocr_vl_sft-train_Bengali.jsonl`
  - 测试 `https://paddleformers.bj.bcebos.com/datasets/ocr_vl_sft-test_Bengali.jsonl`

## 关键训练超参（官方 yaml）
- `max_seq_len=16384`（设为显存允许的最大值；超长截断/丢弃）；全参 lr 5e-6，LoRA 5e-4；warmup_ratio 0.01；cosine。
- ERNIEKit 用 `packing_size=8`；PaddleFormers 用 `padding_free: True` + `gradient_accumulation_steps`。

## 本环境检索技巧（2026-12 会话验证）

1. 代理：`export http_proxy=http://localhost:29808 https_proxy=http://localhost:29808`。
2. GitHub 大文件 raw 直链有时 404/超时，**用 API 兜底**（带 `Accept: application/vnd.github.raw`）：
   `curl -sL -H "Accept: application/vnd.github.raw" "https://api.github.com/repos/<org>/<repo>/contents/<path>"`
3. `curl -sIL` 先探 Content-Length，再决定是否全量下载（Bengali 训练集 22 MB 可下）。
4. paddleocr.ai 页面为 MkDocs HTML：先 `curl` 落盘，再用 python 正则剥 `<script|style>` + 标签得纯文本，`grep` 定位 FAQ。
5. BOS 数据集（`paddleformers.bj.bcebos.com`）经代理可直下。

## 与 paddleformer 仓库的衔接

- `table_human`（3863 train + 100 valid）即 messages 格式、prompt `Table Recognition:`、输出 OTSL——加纯文字识别任务只需换 prompt 为 `OCR:`、assistant 换纯文本。
- 评测：现有 TEDS 通道只服务表格；OCR 文字识别需新增纯文本 NED 通道（思路同官方 eval.py：分布式推理 + Levenshtein 均值），可挂 `paddleformer eval` 子命令。
- 指标方向换算：官方 NED = `dist/max_len`（越低越好）；仓内 `normalized_edit_similarity` = `1 − dist/max_len`（越高越好）。
