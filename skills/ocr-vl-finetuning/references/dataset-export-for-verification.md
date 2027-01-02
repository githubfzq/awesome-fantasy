# 导出 SFT 样本+标注供人工核对（paddleformer 实例）

用户问「已上传/留档的模型是哪个版本、对应数据集多大、导出样本和标注我要自己验证」时，
先定版本与数据谱系，再产出**自包含**导出包（原图 + OTSL + HTML + 预测 + 逐条指标）。

## 1. 先定模型版本与数据版本（不要凭印象）

按顺序读这几处，互相印证：

- `git tag -l` / `git log --oneline` / `git show <tag> --stat`
- `output/ADOPTION_MANIFEST.json`（采纳型产物：source_run / checkpoint / merged_weights / eval）
- `params.yaml`（`train_config`、`model_name_or_path`、`merged_dir`、`eval.data_path`）
- `data/datasets/*.dvc`（md5 + size + nfiles 即数据集版本指纹）
- `data/evaluation/teds/metrics.json`、`report.md`、`results/<ckpt>/source_sweep_report.*`
- `README.md` 顶部基线章节

本仓 2026-12 实例：tag `v1.0` = 上游 `hehe4464/20260713101823` 的 `checkpoint-1200`
（PaddleOCR-VL-1.6 full SFT，1 epoch/1208 steps），权重 `saves/`，指标 TEDS 0.8918/0.8693；
数据集 `table_human`（3863 train / 100 valid，DVC md5 `88ba31a14d715a9869c6965ce54833db.dir`）。

## 2. 数据集包结构（table_human）

```
data/datasets/table_human/
  train.jsonl  valid.jsonl
  images/caseN_table.png
```

jsonl 每行：`{"messages":[{"role":"user","content":"<image>Table Recognition:"},
{"role":"assistant","content":"<OTSL>"}],"images":["images/caseN_table.png"]}`。
case_id 从图片名去 `_table.png` 得到（`case9` 等）。

原始人工标注仍在源目录：`<spiros>/tableimg-html/<case>/p1_t1_final_table.html`
（全量可用；作为 `source_html` 附上比只看 OTSL 更利于人工核对）。

## 3. 导出包做法（可复用 `scripts/export_table_human_dataset.py`）

产物布局：

```
exports/table_human_v1.0/
  README.md  manifest.json  viewer_valid.html
  train/{annotations.jsonl,annotations.csv,images/}
  valid/{annotations.jsonl,annotations.csv,images/}
```

- 每行字段：`split, sample_index, case_id, image, prompt, otsl, html, source_html`；
  `valid` 追加 `prediction_otsl, prediction_html, teds_structure, teds_overall`。
- `html` 用本地 paddlex 转换（**不要**起 Docker）：
  `from paddlex.inference.pipelines.paddleocr_vl.uilts import convert_otsl_to_html`
  （仓库已有封装 `paddleformer.visualize.rendering.render_otsl_for_display`，失败时返回
  `OtslRenderResult.error` 并降级为 raw OTSL）。3963 条全量转换 0 失败。
- `valid` 预测从 `data/evaluation/teds/results/checkpoint-1200/eval.jsonl` 按 case_id join；
  该文件 **`answer` = 模型预测，`label` = 标注真值**（极易看反）。
- 静态核对页 `viewer_valid.html`：内嵌 JSON + `<img loading="lazy">`，三栏
  （原图 / 标注 HTML+OTSL+原始人工 HTML / 预测 HTML），带 case 搜索与「只看 TEDS<1」。
  无浏览器时可用 `node --check` 抽出 `<script>` 做语法校验。
- CSV 用 `utf-8-sig`（Excel 直接打开），长文本内含换行，`wc -l` 行数会大于样本数，正常。
- 导出目录 1GB 级：放 `exports/` 并在 `.gitignore` 加 `/exports/`，避免污染 git status。
- 图像用 `shutil.copy2` 复制（自包含，不依赖源目录）；`manifest.json` 记录模型/数据 md5/数量/指标。

## 4. 常见坑

- 别把 `valid` 的指标当本机重跑：v1.0 是采纳源 run 的 sweep 结果，README 里要写明来源。
- 验证完整性要跑代码：行数、图片数、每行 `otsl`/`html` 非空、valid 100 条全匹配 eval.jsonl、
  `teds_overall` 均值复算 = metrics.json 的 0.8692996583032994。
- 源 HTML 是整页 `<html>` 文档，不是 `<table>` 片段；直接存全文即可。
