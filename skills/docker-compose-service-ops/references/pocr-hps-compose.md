# pocr_hps (PaddleOCR-VL HPS) compose notes

Repo: /home/reese/projects/pocr_hps

## Layout

Three services, all on one inference GPU:

| service | role | host port |
|---|---|---|
| `paddleocr-vl-api` | FastAPI gateway | 38020 |
| `paddleocr-vl-tritonserver` | Triton (layout-parsing, doc-layout, ocr, restructure-pages) | internal |
| `paddleocr-vlm-server` | vLLM serving PaddleOCR-VL-1.6-0.9B | internal |

## Run

```bash
cd /home/reese/projects/pocr_hps
newgrp docker <<'EOF'
docker compose --env-file deploy.env up -d
EOF
```

`deploy.env` (untracked) holds the host-specific values; the repo's own
`.env` is someone else's template and must not be edited.

## Host-specific values in deploy.env

- `HPS_DEVICE_ID` — nvidia device id for both GPU services.
- `HPS_VLM_MODEL_HOST_DIR` — host path of the model dir, bind-mounted at
  `/models` in the vLLM container.
- `HPS_VLM_MODEL_DIR` — the *container* path (`/models`), passed as
  `--model_dir`. Different from the host path.
- `PADDLEX_CACHE_DIR` — persistent cache bind-mounted at `/root/.paddlex`
  in the Triton and gateway containers.
- `PADDLE_PDX_MODEL_SOURCE=bos` — see below.

## Network constraints on this host

- huggingface.co unreachable → PaddleX official models come from Baidu BOS
  (`https://paddle-model-ecology.bj.bcebos.com/paddlex/official_inference_model/paddle3.0.0/{model}_infer.tar`).
  Set `PADDLE_PDX_MODEL_SOURCE=bos` and
  `PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True` on both the Triton service
  and the gateway image build.
- pypi.tuna.tsinghua.edu.cn returns 403 → the Dockerfiles use
  mirrors.aliyun.com.
- VLM weights: ModelScope repo `PaddlePaddle/PaddleOCR-VL-1.6`
  (`model.safetensors` ~1.9 GB) via
  `https://www.modelscope.cn/api/v1/models/{repo}/repo?Revision=master&FilePath={file}`.
  hf-mirror.com also serves the repo if ModelScope is unavailable.

## Gateway build detail

The gateway Dockerfile warms `PP-LCNet_x1_0_doc_ori` at build time via
`create_predictor`, which needs the BOS source env var set BEFORE that
RUN step — setting it only in the final ENV block is too late and the
build will try HuggingFace.

## Endpoint field names differ per route

- `/layout-parsing`, `/doc-layout`: body `{"file": <base64>, "fileType": 1}`
- `/general_ocr/end2end`: body `{"image_raw": <base64>}` (also accepts
  `image_url`); using `file` yields a `TypeError: object supporting the
  buffer API required` 500.

## Verified working

`/health`, `/health/ready`, `/layout-parsing` (text + table markdown),
`/general_ocr/end2end` (text with confidences), `/doc-layout` (page boxes).
Survives `docker compose restart`.
