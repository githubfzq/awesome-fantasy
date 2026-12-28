---
name: paddleocr-finetuning
description: "Use when prepping PaddleOCR finetune data, metrics, sizes."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [OCR, PaddleOCR, FineTuning, DataPreparation, MLOps]
    category: mlops
---

# PaddleOCR Fine-tuning: Data, Metrics, Volume

Two unrelated model systems live under the PaddleOCR brand. Never mix their
data formats, training CLIs, or metrics:

| | Classic stack (PP-OCRv5/v6 det+rec) | VLM stack (PaddleOCR-VL x.y-0.9B) |
|---|---|---|
| Trainer | PaddleOCR repo `tools/train.py` + yaml | PaddleFormers `paddleformers-cli` or ERNIEKit `erniekit` |
| Data format | `img_path<TAB>label` txt lines | JSONL (`messages` or `text_info/image_info`) |
| Granularity | text-line crops (rec) / whole image (det) | line crops or full pages |
| Metrics | rec: Avg Accuracy; det: Hmean | text: Avg NED ↓; table: TEDS; page: OmniDocBench |
| Deploy handoff | `tools/export_model.py` static graph → `model_dir` | merged HF weights → vLLM / genai server |

## Classic stack (det/rec)

Label files (verified against official demo tars
`ocr_rec_dataset_examples.tar` / `ocr_det_dataset_examples.tar`):

```
# rec: image relative path TAB transcription
images/train_word_1.png	Genaxis Theatre
# det: image path TAB JSON list of {transcription, points[[x,y]x4]}
images/train_img_61.jpg	[{"transcription": "Ave", "points": [[655,287],[698,287],...]}, ...]
```

- Unreadable text in det labels → `"transcription": "###"`.
- Train/eval: `tools/train.py|eval.py -c configs/{det,rec}/PP-OCRv5/...yml -o
  Train.dataset.data_dir=... Train.dataset.label_file_list=[...]` (v6 models
  reuse the v5 config layout; swap config file per model).
- Export: `tools/export_model.py` → `inference.{json,pdiparams,pdmodel}`; this
  static graph is what PaddleX/Triton deployments load.
- Volume anchors: official rec test set 1.1w line images; det test set 2677.
  Public corpora: ICDAR2019-LSVT (45w, 5w fully labeled), street-view line
  rec (29w, 21w labeled), synthetic Chinese doc rec (364w). Vertical-domain
  fine-tune: 数千~数万 line crops typical.

## VLM stack (PaddleOCR-VL)

Two accepted formats:

1. PaddleFormers `messages` (used by in-repo table SFT):
```json
{"messages": [{"role":"user","content":"<image>OCR:"},
              {"role":"assistant","content":"<text>"}],
 "images": ["images/x.jpg"]}
```
2. ERNIEKit `text_info`/`image_info` (official PaddleOCR docs point here):
```json
{"image_info": [{"matched_text_index": 0, "image_url": "./x.png"}],
 "text_info": [{"text": "OCR:", "tag": "mask"},
               {"text": "<text>", "tag": "no_mask"}]}
```

Prompt→output-format contract: `OCR:`→plain text, `Table Recognition:`→OTSL,
`Formula Recognition:`→LaTeX, `Chart Recognition:`→Markdown. `mask` = query
(no loss), `no_mask` = response (loss); they must alternate.

- Volume anchor: official Bengali OCR demo D=29605, 2 epochs (max_steps=926,
  B=8 A=8 G=1); NED 0.8214→0.0064. Table SFT can be much smaller (~4k rows).
  DPO preference data: thousands of pairs suffice.
- Eval: Avg NED (normalized Levenshtein, lower is better) via standalone
  `eval.py`; table tasks use TEDS on OTSL→HTML trees; page parsing uses
  OmniDocBench.
- Official demo data (BOS, direct download):
  `https://paddleformers.bj.bcebos.com/datasets/ocr_vl_sft-train_Bengali.jsonl`
  (29605 rows) and `.../ocr_vl_sft-test_Bengali.jsonl` (395 rows).

## Deployment gotchas (HPS / service layer)

- High-stability serving (HPS) = Triton + FastAPI gateway; precision eval
  stays in the trainer — the service layer only offers /health readiness.
- Pipeline config (`pipeline_config.yaml`) selects modules; VL recognition
  genai backend `vllm-server` points at an external genai vLLM container.
  Fine-tuned VLM weights land via `HPS_VLM_MODEL_DIR`, not the pipeline yaml.
- PP-DocLayoutV3 layout stage has no public training channel — only the VL
  recognition model is fine-tunable in the VL pipeline.

## Sources workflow for this domain

User expects grounded answers with clickable, HTTP-200-verified links. Lessons
from the 2026-12-15 session (proxy `http://localhost:29808`):

- GitHub blob URLs 404 on the wrong branch. Check
  `api.github.com/repos/<org>/<repo>` → `default_branch` first. Real examples:
  PaddleFormers=`develop`, PaddlePaddle/ERNIE=`release/v1.5`,
  PaddleX=`release/3.8`. Re-emit corrected links when originals 404 — the user
  cannot click through 404s.
- `raw.githubusercontent.com` may 404 even for existing files; fetch file
  content via the contents API with header
  `Accept: application/vnd.github.raw`.
- curl exit 000 ≠ 404. On proxy networks, use `--retry 3 --retry-delay 2` and
  re-issue; 000 twice can still yield 200. Only a real 404 means absent.
- A GitHub-Pages 404 body can hide behind a retry that finally succeeds —
  check returned bytes/title, not curl timing alone.
- Download official demo tars to verify label formats with real bytes rather
  than trusting prose descriptions
  (`paddle-model-ecology.bj.bcebos.com/paddlex/data/ocr_{rec,det}_dataset_examples.tar`).

## References

- `references/official-links.md` — verified official doc/data URLs (branches
  matter: PaddleFormers=develop, ERNIE=release/v1.5, PaddleX=release/3.8).
