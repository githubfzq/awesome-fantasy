# Verified URI-form behaviour and web-UI lookup (mlflow 3.18.0)

Everything here was measured against a local tracking server (mlflow 3.18.0),
not read from docs. Re-verify if mlflow is upgraded.

## Landing layout per URI form (same ModelVersion)

The download destination differs by URI form — this is the trap.

| `--artifact-uri` | lands under `--dst-path` | extra `model/` dir? |
|---|---|---|
| `models:/<name>/<numeric_version>` | `<dst>/*` | **no** |
| `runs:/<run_id>/model` (ModelVersion `source`) | `<dst>/model/*` | yes |
| `mlflow-artifacts:/0/<run_id>/artifacts/model` | `<dst>/model/*` | yes |

For a serving entrypoint that expects `/models/llm/config.json`, only the
`models:/<name>/<version>` form is correct — no flatten step needed.
`runs:/…/model` and `mlflow-artifacts:/…/model` land an extra `model/` level
because the URI addresses the run's `model` subdirectory itself.

## Fixture pitfall that produced a wrong conclusion

A first test fixture put the weights in `weights/model/` and logged with
`artifact_path="model"`, producing `artifacts/model/model/*`. That made it
look like every download adds a `model/` layer and that a flatten step is
mandatory. The real uploader logs `mlflow.log_artifacts(<dir>,
artifact_path="model")` where `<dir>` holds the weight files **directly**.

Correct fixture → correct result:

```
weights/{config.json, model.safetensors}      # files directly in <dir>
log_artifacts("<weights_dir>", artifact_path="model")
=> artifacts/model/{config.json, model.safetensors}
=> models:/<name>/<version> downloads to <dst>/{config.json, model.safetensors}
```

Rule: reproduce the uploader's `artifact_path` and nesting exactly before
concluding anything about landing layout.

## `mlflow-artifacts:` needs a real tracking URI

With only a local file/sqlite store it fails:

```
MlflowException: When an mlflow-artifacts URI was supplied, the tracking URI
must be a valid http or https URI, but it was currently set to
sqlite:///tmp/mlflow.db. Perhaps you forgot to set the tracking URI to the
running MLflow server.
```

`models:/` also needs the tracking URI (the version is resolved server-side).

## Web UI: where the artifact URI actually is

Two levels deep — the registry version page does **not** show a URI field.

1. `Registered Models` → `<name>` → `Version N`
   - shows `Source Run: <friendly-name>` (e.g. `unleashed-lynx-471`) — a link, no URI
   - shows the version's tags in the Tags table (this is where `tag: v1.1.1` lives)
2. Click `Source Run` → run page → **Artifacts** tab
   - shows `Path: mlflow-artifacts:/0/<run_id>/artifacts/model` ← the URI
   - the browser URL also carries it: `#/experiments/<exp_id>/runs/<run_id>/artifacts/<path>`

So a human can find the URI, but it is run-scoped, not tag-scoped: the tag
still has to be resolved to a version first. Practically: look up the version
number once in the UI (or via one `search-versions` REST call), then a single
`mlflow artifacts download --artifact-uri models:/<name>/<version>` finishes
the job with no extra steps.

## REST endpoints that expose the same data

```bash
# tag -> version + source (search path, no name validation)
curl -sS -u "$MLFLOW_TRACKING_USERNAME:$MLFLOW_TRACKING_PASSWORD" \
  "$MLFLOW_TRACKING_URI/api/2.0/mlflow/registered-models/<name>/search-versions?filter=name%3D%27<name>%27"

# what the UI's Artifacts page renders (root_uri + file list)
curl -sS "$MLFLOW_TRACKING_URI/api/2.0/mlflow/artifacts/list?run_id=<run_id>"
# -> {"root_uri": "mlflow-artifacts:/0/<run_id>/artifacts", "files": [{"path": "model", "is_dir": true}]}
```

Note `registered-models/<name>/search-versions` 404s on some builds; the
working forms are `registered-models/search?filter=name='<name>'` and
`model-versions/search?name=<name>`.

## CLI capability check

`mlflow artifacts download --help` exposes only `--run-id`,
`--artifact-path`, `--artifact-uri`, `--dst-path` — no flatten/exclude
option. There is no `mlflow models`/`registry` CLI subcommand, so tag lookup
has no pure-CLI path.

## Reproducible local check

Start a server, then exercise all three URI forms:

```bash
mlflow server --host 127.0.0.1 --port 15500      # MLFLOW_HOME set
# register a version whose source is runs:/<run_id>/model with tags tag=v1.1.1
mlflow artifacts download --artifact-uri models:/<name>/<ver> --dst-path /tmp/a
mlflow artifacts download --artifact-uri runs:/<run_id>/model --dst-path /tmp/b
mlflow artifacts download --artifact-uri mlflow-artifacts:/0/<run_id>/artifacts/model --dst-path /tmp/c
find /tmp/a /tmp/b /tmp/c
```

Gotcha when scripting this: `mlflow.start_run()` prints an emoji banner
("🏃 View run ...") to stdout, so extract the run id with a regex
(`\b[0-9a-f]{32}\b`) rather than taking stdout verbatim.
