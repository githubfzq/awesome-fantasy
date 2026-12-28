# Verified Official Links (PaddleOCR fine-tuning domain)

All URLs below were fetched and verified HTTP 200 on 2026-12-15 via proxy
`http://localhost:29808`. Branch names matter — these repos do NOT use `main`:

## Documentation

| Topic | URL | Default branch |
|---|---|---|
| PaddleFormers PaddleOCR-VL best practice (SFT tutorial, NED eval, data volume) | https://github.com/PaddlePaddle/PaddleFormers/blob/develop/examples/best_practices/PaddleOCR-VL/README.md | `develop` |
| PaddleFormers dataset format (messages multimodal: `messages`+`images`+`<image>`) | https://github.com/PaddlePaddle/PaddleFormers/blob/develop/docs/zh/dataset_format.md | `develop` |
| ERNIEKit PaddleOCR-VL SFT (`text_info`/`image_info`, OTSL/LaTeX/Markdown contracts) | https://github.com/PaddlePaddle/ERNIE/blob/release/v1.5/docs/paddleocr_vl_sft_zh.md | `release/v1.5` |
| PaddleOCR PaddleOCR-VL algorithm page (FAQ: fine-tune → ERNIEKit) | https://www.paddleocr.ai/latest/version3.x/algorithm/PaddleOCR-VL/PaddleOCR-VL.html | — |
| PaddleOCR text recognition module (PP-OCRv6 rec: models, train/eval/export, demo data) | https://www.paddleocr.ai/latest/version3.x/module_usage/text_recognition.html | — |
| PaddleOCR text detection module (PP-OCRv6 det: models, train/eval, Hmean) | https://www.paddleocr.ai/latest/version3.x/module_usage/text_detection.html | — |
| PaddleOCR 通用中英文 OCR 数据集 (LSVT 45w/5w, 街景行识别 29w/21w, 合成 364w) | https://www.paddleocr.ai/latest/datasets/datasets.html | — |
| PaddleOCR data annotation (X-AnyLabeling, PaddleOCR-VL pre-labeling) | https://www.paddleocr.ai/latest/data_anno_synth/x_anylabeling.html | — |
| PaddleX 高稳定性服务化部署 (HPS: Triton SDK, pipeline_config.yaml, instance_group) | https://github.com/PaddlePaddle/PaddleX/blob/release/3.8/docs/pipeline_deploy/serving.md | `release/3.8` |

## Official demo datasets (direct download, byte-verified)

| Dataset | URL | Verified size |
|---|---|---|
| Bengali OCR VL train | https://paddleformers.bj.bcebos.com/datasets/ocr_vl_sft-train_Bengali.jsonl | 29605 rows / 22.6 MB |
| Bengali OCR VL test | https://paddleformers.bj.bcebos.com/datasets/ocr_vl_sft-test_Bengali.jsonl | 395 rows |
| Classic rec demo (`path<TAB>text`) | https://paddle-model-ecology.bj.bcebos.com/paddlex/data/ocr_rec_dataset_examples.tar | 4468 train + 2077 val |
| Classic det demo (`path<TAB>[{transcription,points}]`) | https://paddle-model-ecology.bj.bcebos.com/paddlex/data/ocr_det_dataset_examples.tar | 200 train + 50 val |

## Fetch recipes that worked through the proxy

```bash
export http_proxy=http://localhost:29808 https_proxy=http://localhost:29808
# GitHub raw files often 404; use contents API with raw accept header:
curl -sL -H "Accept: application/vnd.github.raw" \
  "https://api.github.com/repos/PaddlePaddle/PaddleFormers/contents/docs/zh/dataset_format.md"
# curl 000 ≠ 404: retry before concluding absence
curl -s --retry 3 --retry-delay 2 --max-time 120 -o out.html "<url>"
# GitHub Pages 404 body can hide behind a successful status: check bytes/title
```
