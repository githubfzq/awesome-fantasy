# daxllm serve: MLflow Registry pull path (concrete instance)

Repo: `common/daxllm/deploy` (branch `deploy`). Entrypoint pulls weights before
launching SGLang, so the CLI-equivalent must land files exactly where the
entrypoint expects them.

## Registry layout

| Role | Registry name | Example tag |
|------|---------------|-------------|
| merged target LLM | `daxllm` | `v1.0` / `v1.1.1` |
| DFlash draft | `dflash` | `v1.0` |

- Registry names must not contain `/` or `:` (mlflow 3.16+ by-name lookup
  rejects them; names were migrated from `daxllm/llm`, `daxllm/dflash` in 2026-09).
- Tags live in the ModelVersion's `tag` key (VERSION_TAG_KEY = "tag"); two
  independent tags, no cross-checking at deploy time.
- Upload side logs with `artifact_path="model"` under experiment
  `daxllm-registry` pinned to `s3://daxllm-prod/mlflow-artifacts`
  (override: `MLFLOW_ARTIFACTS_DESTINATION` / `--artifacts-destination`;
  old bucket `oneaix-ai` is closed to this AccessKey).

## The helper: deploy/serve/pull_models.py

- Searches `name='daxllm'` (or `dflash`) via `search_model_versions`,
  matches `tags["tag"] == tag`, reads `source` (`runs:/<run_id>/model`) from
  the search entity — never `get_model_version`.
- Downloads with `mlflow.artifacts.download_artifacts(source, dst_path)` into
  `/models/llm` and `/models/dflash` (MODEL_ROOT default `/models`).
- Idempotent: non-empty destination → skip download, tag still validated.
- Called by `deploy/serve/entrypoint.sh` with `--llm-tag / --dflash-tag /
  --model-root / --tracking-uri`; required env: `LLM_TAG`, `DFLASH_TAG`,
  `MLFLOW_TRACKING_URI`.

## CLI equivalent (verified against entrypoint layout)

```bash
# 1. resolve tag → version + source
curl -sS -u "$MLFLOW_TRACKING_USERNAME:$MLFLOW_TRACKING_PASSWORD" \
  "$MLFLOW_TRACKING_URI/api/2.0/mlflow/registered-models/daxllm/search-versions?filter=name='daxllm'" \
  | python -c "import json,sys; d=json.load(sys.stdin); \
v=[x for x in d.get('versions',[]) if x['tags'].get('tag')=='v1.1.1'][0]; \
print(v['version'], v['source'])"

# 2. download both roles
mlflow artifacts download --artifact-uri "models:/daxllm/<version>" --dst-path /models/llm
mlflow artifacts download --artifact-uri "models:/dflash/<version>" --dst-path /models/dflash
```

Files land directly under `/models/llm` (source already points at the
`model` subdir), matching the entrypoint. `ls /models/llm` showing
safetensors etc. == ready to serve.

## Env vars (from docs/deploy.md「客户端凭证」)

Tracking (prod is intranet, e.g. `http://mlflow.prod.1datatm.info`; dev
`http://127.0.0.1:15000`): `MLFLOW_TRACKING_URI`,
`MLFLOW_TRACKING_USERNAME`/`MLFLOW_TRACKING_PASSWORD` (prod basic-auth
accounts `daxllm-upload` / `daxllm-serve`; dev omits them).

OSS direct download (same key set as `deploy/mlflow/.env`):
`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`
(=cn-shanghai), `MLFLOW_S3_ENDPOINT_URL`
(=https://oss-cn-shanghai.aliyuncs.com),
`MLFLOW_BOTO_CLIENT_ADDRESSING_STYLE=virtual`,
`AWS_REQUEST_CHECKSUM_CALCULATION=when_required`,
`AWS_RESPONSE_CHECKSUM_VALIDATION=when_required`.

Intranet proxy (optional): `HTTP_PROXY`/`HTTPS_PROXY=http://127.0.0.1:29808`
with `NO_PROXY=localhost,127.0.0.1,.aliyuncs.com` — OSS downloads must stay
direct; healthcheck hits 127.0.0.1 too.

## Serve-side consumption (what the pull feeds)

entrypoint.sh launches `python3 -m sglang.launch_server --model-path
/models/llm` (+ `--speculative-algorithm DFLASH --speculative-draft-model-path
/models/dflash --disable-cuda-graph` when `/models/dflash` exists and
`ENABLE_DFLASH=1`). So a manual pull is only "equivalent" if both roles end
up populated; a single-role pull can still start the server (DFlash flags
skipped), but speculative decoding silently stays off.

## Gotchas observed

- mlflow is not preinstalled on dev machines; comes from
  `uv sync --extra tracking` (`mlflow[genai,auth]>=3.10.0`); run CLI via
  `uv run mlflow ...` so the project env resolves it.
- Docker bridge: tracking URI must be a reachable host/domain, never
  `127.0.0.1` (that's the container itself); `--network host` form can use
  localhost.
- Large pull (~17 GiB) takes hours at ~2MiB/s internal bandwidth; healthcheck
  start_period is 3h for this reason. Persistent volume for `/models`.
