---
name: mlflow-registry-model-pull
description: "MLflow Registry: pull weights by tag via CLI/REST."
tags: [MLflow, Model Registry, artifacts, CLI, OSS, serving]
version: 1.0.0
---

# MLflow Registry: pull model weights by tag (CLI/REST equivalents)

## When to use

When a serving entrypoint / deployment script pulls weights from an MLflow
Registry via Python (`mlflow.artifacts.download_artifacts` +
`MlflowClient.search_model_versions`) and you need the **equivalent
`mlflow` CLI / REST command** to run the same download manually — e.g. to
smoke-test a version, stage weights on a machine the entrypoint never runs
on, or verify a tag before deploying.

## The core gotcha: tags are not resolvable through the CLI

`mlflow artifacts download --artifact-uri models:/<name>/<tag>` does **not**
resolve non-numeric segments as tags — they are treated as stage/alias names.
The CLI only accepts a numeric version or a stage. So the recipe is always:

1. Resolve the tag to the numeric version + artifact source (REST or Python).
2. Download with the numeric version URI.

**Step 1 — resolve tag → version + source** (REST, no mlflow needed):

```bash
curl -sS -u "$MLFLOW_TRACKING_USERNAME:$MLFLOW_TRACKING_PASSWORD" \
  "$MLFLOW_TRACKING_URI/api/2.0/mlflow/registered-models/<name>/search-versions?filter=name='<name>'" \
  | python -c "import json,sys; d=json.load(sys.stdin); \
v=[x for x in d.get('versions',[]) if x['tags'].get('tag')=='<tag>'][0]; \
print(v['version'], v['source'])"
# e.g. 7  runs:/<run_id>/model
```

Use `search-versions`, **not** the by-name `get` endpoint: mlflow 3.16+
rejects names containing `/` or `:` on the by-name lookup path, while search
is the one read path that does not validate the name. Python helpers in the
wild (e.g. daxllm's `pull_models.py`) deliberately read `source` from the
search entity for the same reason — mirror that behavior.

**Step 2 — CLI download** (version number from step 1):

```bash
mlflow artifacts download \
  --artifact-uri "models:/<name>/<version>" \
  --dst-path /models/<role>
```

ModelVersion artifact roots land files directly under `dst_path` when the
version was logged with `artifact_path="model"` — no flattening needed.
Repeat per role (e.g. llm + dflash) with independent tags.

## OSS direct-download env set (tracking server runs `--no-serve-artifacts`)

With `--no-serve-artifacts` the tracking server only stores metadata; the
client downloads artifacts **directly from object storage**. Required env
vars (values shared with the tracking server's own `.env`):

```bash
export MLFLOW_TRACKING_URI=http://<tracking-host>:15000
export MLFLOW_TRACKING_USERNAME=<account>   # prod basic-auth only
export MLFLOW_TRACKING_PASSWORD=***
export AWS_ACCESS_KEY_ID=<AccessKey>        # same key as tracking server
export AWS_SECRET_ACCESS_KEY=<Secret>
export AWS_DEFAULT_REGION=<region>
export MLFLOW_S3_ENDPOINT_URL=https://oss-<region>.aliyuncs.com
export MLFLOW_BOTO_CLIENT_ADDRESSING_STYLE=virtual      # OSS rejects path-style
export AWS_REQUEST_CHECKSUM_CALCULATION=when_required   # OSS lacks CRC32 trailer
export AWS_RESPONSE_CHECKSUM_VALIDATION=when_required
```

Aliyun OSS-specific errors and their cause:
- `NoCredentialsError` — missing AWS_* vars
- `SecondLevelDomainForbidden` — addressing style not `virtual`
- `STREAMING-UNSIGNED-PAYLOAD-TRAILER` — checksum switches not `when_required`

Env vars can be loaded from a dotenv file: `mlflow --env-file .env.local artifacts download ...`

## Behavioral differences vs the Python helper

- **Idempotency**: helpers commonly skip downloads when the destination
  directory is non-empty (only validating the tag). The CLI re-downloads
  every run — keep the destination populated if you want cache reuse.
- **Tag resolution**: only step 1 above gives tag-based behavior; the CLI
  itself is strictly version/stage-based.
- Large weights (~10–20 GiB) download slowly; expect hours at internal
  bandwidth. Prefer a persistent volume for `/models`-style caches.

## Derive equivalence from the repo's own code first

Before writing any equivalent command, read the helper the deployment script
actually calls (`pull_models.py`-style: tag key name, registry names,
`artifact_path`, destination layout, idempotency rule). The CLI equivalent
must reproduce *its* landing layout, not a generic one — a mismatch (e.g.
extra `model/` subdirectory) silently breaks the entrypoint that consumes
the weights.

See `references/daxllm-serve-pull.md` for the daxllm repo's concrete
pull path (registry names, tags, OSS bucket, entrypoint consumption).
