# OCR 产线模块清单与「数据集条数 ≠ 标注数」审计

## 经典 OCR 产线的三类 SubModules

HPS / PaddleX 的 `pipeline_config.yaml` 里，OCR 产线包含三个 SubModules，
回答"有哪些模块/怎么微调"时不能只说 det + rec：

| 模块 | 官方模型 | 职责 | 指标 |
|---|---|---|---|
| `TextDetection` | `PP-OCRv6_medium_det`（PPLCNetV4 + RepLKFPN） | 图 → 文本行四点框 | 检测 Hmean（%，越高越好） |
| `TextLineOrientation` | `PP-LCNet_x1_0_textline_ori` | 文本行 0°/180° 二分类，纠正倒置行后再识别 | 分类准确率 |
| `TextRecognition` | `PP-OCRv6_medium_rec`（PPLCNetV4 + LightSVTR + CTC/NRTR 多头） | 行图 → 文本 | 识别 Avg Accuracy（%） |

注意 PP-OCRv6 官方指标基于**内部多场景评估集**，与 v5/v4 的通用评估集不可直接对比。

官方模块文档 URL（分支无关，均在 paddleocr.ai）：
- 文本行方向分类：`https://www.paddleocr.ai/latest/version3.x/module_usage/textline_orientation_classification.html`
  （文档内锚点名为 `textline_orientation_classification.html`，不是 `textline_orientation.html`）
- 文本检测 / 文本识别：见 `references/official-links.md`

方向分类模块同样走 PaddleOCR repo 的 `tools/train.py` + 对应 yml，
标签格式与 rec 同构（`图片路径<TAB>类别`），由 det 的四点框裁出行图后打方向标签。

## VL 产线的模块边界

`pipeline_config_vllm.yaml`（PaddleOCR-VL-1.6）里 `SubModules` 只有
`LayoutDetection`（PP-DocLayoutV3）与 `VLRecognition`（PaddleOCR-VL-1.6-0.9B，
genai backend `vllm-server`）。版面阶段无公开训练通道，**只有 VL 识别模型可微调**，
产物经 `HPS_VLM_MODEL_DIR` 交给 genai vLLM 服务加载，而不是改 pipeline yaml。

## 数据集条数 ≠ 标注数：差分审计

用户问"多少量级""为什么被排除的样本没满足什么条件"时，**不要用
"图数 − 数据条数"整体解释差额**。必须做三方差分：

1. 数三方基数：原始图像目录计数 / 标注状态文件 `status.json` 的取值分布 /
   构建产出 jsonl 行数。
2. 读状态机取值域：表格标注流水线里 `folders[case]` 有
   `completed` / `saved` / `uncompleted` 三态；构建脚本**只收 `completed`**，
   `saved` 的图会被静默丢掉。
3. 套用构建脚本自己的跳过规则（读代码）：显式排除表、
   `invalid_html_reason()`（空文件 → `empty_html`，无 `<table>` → `no_table`）、
   图片缺失即报错。
4. **比时间戳**：标注状态文件 mtime 晚于数据集 jsonl mtime ⇒ 差额是
   "标注新增后未重建"，不是质量问题。这条通常解释掉最大一块。
5. 看被显式排除样本的**内容**并说明理由（例：排除的是 Subtotal/TAX/
   Grand Total 这类单列无合并单元格小计表，与复杂表格结构化目标不匹配）。

2026-12-15 实例：499 的差额 = 46(saved) + 26(uncompleted 有图) +
1(空 HTML) + 425(标注后未重建)；重建可用池 4387 vs 现有 3963 (+10.7%)。
