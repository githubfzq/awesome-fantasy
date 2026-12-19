---
name: docker-compose-service-ops
description: Fix docker compose errors and organize deployment config.
version: 1.2.0
author: Reese.Fan (reese.fan@oneaix.com), Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [docker, docker-compose, deployment, troubleshooting, services]
    related_skills: [repo-dev-server-bootstrap, systematic-debugging]
---

# Docker Compose ops in an existing repo

## When to Use

- The user reports a `docker compose` command error (`ps`, `config`, `up`,
  `build`) in a repo that already has a compose file.
- The user asks to start, stop, or inspect "the service(s)" of a repo that
  is deployed via compose.
- The user asks to turn local/one-off deployment artifacts into a tracked
  customer deployment baseline: a per-customer branch, a `config/<customer>/`
  directory, folding a `compose.local.yaml` overlay into the tracked compose
  file, or excluding machine-local files from git. Read section 7 before
  editing anything.

Class of task: make the compose file parse and behave correctly in the user's
checkout, then run the requested lifecycle operation (usually stop), and
report the real container state.

## 1. Read the error before touching anything

Run the failing command verbatim; the parse error names the offending
variable or syntax. Then confirm the file the user means — repos often ship
several compose files (`docker-compose.yml`, `docker-compose.dev.yml`, plus
`.bak.*` copies). Use the one the user invoked; check `docker compose ls` to
see which config file the running project actually came from.

`docker compose config --services` is a cheap way to re-trigger a parse
error without starting anything.

## 2. Missing required variables (`:?` interpolation)

A message like `required variable X is missing: X_must_be_set_...` means the
compose file declares `X=${X:?...}` — compose refuses to parse the project at
all until `X` is defined in the environment or in the project's `.env`.

Derive the correct value from the repo, never guess it:

1. Find every consumer of the variable (`grep -rn '<VAR>' --include='*.yml'
   --include='Dockerfile*' --include='*.sh'`). A build arg usually has a
   matching `ARG` in the Dockerfile and a file-naming convention such as
   `COPY /app/.env.${VAR}`.
2. List the candidate files that exist in the repo (`.env.dev`, `.env.beta`,
   `.env.production`, ...) and pick the tier the user's deployment actually
   is — infer it from which env file the running containers were built from,
   the values in the user's `.env`, or the tier documented in the Dockerfile
   comment.
3. Define it in BOTH places:
   - the local `.env` (what compose actually reads), and
   - the tracked template `.env.example` (so the next clone does not hit the
     same error).

Pitfall: the local `.env` is often gitignored while `.env.example` is
tracked. Editing only the template leaves the running checkout broken;
editing only `.env` leaves every fresh clone broken.

Pitfall: `read_file` refuses `.env`-style files as secret-bearing. Use
`terminal` (grep/sed) for those, and never echo secret values into your
reply.

## 3. Verify the parse, then the state

```bash
docker compose config --services   # parses; still errors if interpolation is broken
docker compose ps -a                # -a shows exited containers too
```

`docker compose ps` alone shows only running containers and will silently
hide the exited ones you are trying to diagnose — use `-a` when the question
is "what state is each container in".

## 4. GPU deployments and resource measurements

Before starting GPU services, render the exact merged config and verify every inference service is pinned to the intended physical device:

```bash
docker compose --env-file deploy.env -f compose.yaml -f compose.local.yaml config --format json
```

Inspect each GPU service's `deploy.resources.reservations.devices[].device_ids`; do not infer device selection from `.env` names or from which GPU appears first inside a container. Keep API-only services out of the GPU reservation unless they actually run inference.

For multi-container GPU stacks, measure both total device use and per-container use. Sample `nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader,nounits` for total occupancy; map host PIDs from `docker top <container> -eo pid` to `nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader,nounits` to attribute memory to each service. Record un-attributed processes as baseline/other use instead of assigning their memory to the OCR service.

When tuning the vLLM backend of a PaddleOCR-VL deployment (the
`max-model-len` / `max-num-seqs` / `gpu-memory-utilization` triple), read
`references/vllm-serving-config.md` — it covers what each knob actually
limits, how the KV cache decides real concurrency, and why a service-level
`max_tokens` must fit inside `max-model-len`.

When comparing deployed model or memory behavior, trace the complete runtime path: build command and context, Dockerfile `ARG`/`ENV`, build-time transforms, image `Entrypoint`/`Cmd`, Compose overrides, effective config loader, and referenced model files. Inspect the running container's actual command and selected config; compare model classes, versions, inference settings, resolved model paths, and weight hashes. A customer build argument can select and package a config without selecting a different architecture by itself. A similarly named `*_ori.py` may point to another customer's model directory; verify the actual `model_file` or `engine_path` values before using it as an unencrypted substitute. Do not infer the running backend from an unused Dockerfile variant. See `references/customer-model-config-tracing.md` for the config and weight verification procedure.

Capture a service-idle baseline and a post-start idle sample, then test a fixed image set at explicit concurrency levels. Separate cold-start/warm-up latency from steady-state latency because lazy model loading can make the first request much slower. Save raw per-request results and GPU samples; compute percentiles from the raw latency list with a standard nearest-rank or interpolation method rather than trusting a hand-rolled floor index.

Pitfall: aggregate `nvidia-smi` memory includes unrelated processes and all co-resident services, so it cannot support a per-service VRAM claim without PID attribution. Pitfall: a benchmark's first request may load model weights, so mixing it into warm-request percentiles distorts the comparison.

## 5. Stopping services: profiles matter

`docker compose stop` only touches services in the **default profile**.
Services behind a profile (`profiles: [neo4j]`, `[full]`, …) keep running and
will still show up as Up in `docker compose ps`.

```bash
docker compose stop                                     # default-profile services
docker compose --profile neo4j --profile full stop neo4j   # profile-gated service
```

Read the `profiles:` keys in the compose file before assuming `stop` covered
everything; then confirm with `docker compose ps -a` and `docker compose ls`
that the project no longer reports as running.

Prefer `stop` over `down` when the user says "停掉 / 停一下": `down` removes
containers, networks, and can remove volumes, which is destructive and
harder to undo. Only `down` when the user explicitly asks to tear down.

## 6. Report actual state

State plainly what was fixed, what was verified (with the command output),
and what was left running or untouched. If a container was already exited
before you started, say so — do not imply you started or fixed it.

## 7. Splitting a local override into a tracked deployment config

Repos often carry a `compose.local.yaml` / `compose.local.env` plus a
`vlm_server_config.local.yaml` — machine-specific overlays that were never
meant to be tracked. When the task is to turn that into a deliverable
deployment baseline, the shape that works:

1. Fold every override the overlay contributed into the tracked compose file,
   replacing hardcoded host paths with `${VAR:-default}` so the file stays
   portable.
2. Move the customer-specific values into a dedicated directory
   (`config/<customer>/`), not into the generic file — a per-customer `.env`,
   the server config, and a README describing the deployment steps.
3. Delete the overlay files and gitignore the machine-local originals
   (`*.local.env`, `*.local.yaml`, one-off scripts, `DEPLOY*.md` notes,
   cache dirs) so they do not come back into the repo.
4. Leave host paths that are only known on the target machine as explicit
   placeholders with a TODO marker, and record in the README that they get
   filled in and committed after the first real deployment. Do not guess
   them and do not hardcode this machine's paths.

Validate before committing, and again after deleting the overlay:

```bash
docker compose --env-file config/<customer>/<customer>.env config
```

Pitfall: `docker compose config` silently succeeds with an empty value for an
unset `${VAR}` — if the variable was referenced without a default, the mount
becomes the host root. Check the rendered `volumes:` and `devices:` entries,
not just the exit code.

Pitfall: the compose file's published port should stay exactly as the
upstream project defines it. Adding a host-IP restriction
(`127.0.0.1:38020:8080`) changes who can reach the service — it is a
**behavior change, not a cleanup**. When folding a local overlay into the
tracked compose file, copy the *values* the overlay contributed and leave
every unrelated line byte-identical to upstream; a "harmless-looking"
tightening of a port binding changes the service's reachability and the
user will notice it as an unexplained regression. Leave it alone unless the
user asks for it.

## 8. First-boot cold start vs. the healthcheck window

A container that downloads models on first boot can outlast its healthcheck
budget, and compose then reports `dependency failed to start: container X is
unhealthy` even though the stack is fine. Measure the real cold start with an
empty cache instead of guessing:

```bash
# empty cache, real volumes, same shm settings as the compose file
docker run -d --name coldstart-test --gpus device=0 --shm-size 4gb \
  -v <cache>:/root/.paddlex -e PADDLE_PDX_MODEL_SOURCE=bos <image>
# then poll readiness and read the per-model load timestamps from the log
docker logs coldstart-test | grep -E "successfully loaded"
```

Compare the elapsed time against the service's `start_period` + `retries *
interval` in the compose file, and put the measured number in the deployment
README so the operator knows what to expect.

Pitfall: running a Triton-style service outside compose means passing
`--shm-size` yourself; without it the Python backend fails with `Unable to
initialize shared memory`. Read the `shm_size` setting from the compose file
rather than copying the command.

Pitfall: a compose `up` that fails on an unhealthy dependency is not a
broken image — check whether the dependency was simply still loading. Recreate
the containers once the models are cached and the same command succeeds.

Pitfall: **every service that loads models must mount the same cache
directory.** A service that downloads models without the mount puts them in
container-local storage, so every container recreate re-downloads the whole
model set — invisible in the compose file and indistinguishable from a slow
first boot. Audit it by listing the mounts of each running container against
the services that load models:

```bash
docker inspect <container> --format '{{range .Mounts}}{{.Source}} -> {{.Destination}}{{println}}{{end}}'
```

A cache dir mounted on one service but not its sibling that loads the same
models is the usual cause of a large unexplained first-boot cost.

## 9. Pitfalls

- A parse error in one compose file makes EVERY compose command in that
  directory fail, including read-only ones like `ps`; fix the variable
  before diagnosing container health.
- `.bak.*` and `.bak.tidy.*` copies of the compose file and Dockerfile are
  common leftovers — grep them too when tracing a variable's history, but
  never edit them as the fix.
- `docker compose ls` counts running containers per project; a project
  showing `running(2)` means two containers are still up even if the
  default-profile `stop` appeared to succeed.
- An image tag still points at the old image id until the container is
  recreated. After `docker compose build`, confirm the *running* container
  uses the new id with `docker inspect -f '{{.Image}}' <container>`, and
  recreate it — a rebuild alone changes nothing for the running stack.
- A stale container from an older image can make a fixed bug look unfixed.
  Compare the running container's image id against `docker images` before
  concluding that a rebuild did not take effect.

## 10. Deployment-config repos that ship the same file twice

A customer deployment repo often carries the same configuration file at two
levels: a customer-facing copy at the top of the customer directory (what
people edit and what gets archived) and a copy inside the deploy package
(e.g. `idp/conf/appconf/`) that an installer script copies into the live
config directory at install time. Editing the customer-facing copy changes
nothing at runtime, and the two drift apart silently over many commits.

Rule: before applying any config fix in such a repo, find the file that the
installer actually consumes, and diff it against the customer-facing copy:

```bash
grep -rn 'cp .*appconf\|cp .*unifyConfig' <customer>/<version>/**/scripts/*.sh
git show HEAD:<customer>/<version>/<config-file> > /tmp/top.<ext>
diff /tmp/top.<ext> <customer>/<version>/<package>/conf/appconf/<config-file>
```

Report the drift explicitly and ask whether to sync the packaged copy
forward or roll the customer-facing copy back — do not silently pick one.

## 11. Porting a compose stack into a convention-bound deployment repo

When the user asks to move a service stack from one project into a deployment repo, the TARGET repo's conventions win. You are not copying the source project's layout.

Order of work:

1. Read the target repo's conventions before writing anything: which directory holds global config, which holds per-service files, which single file the installer actually consumes, how images arrive (pre-built tar vs `build:`), and how the entry script invokes compose. Match those.
2. Decide multi-service vs one-file-per-service by reading the entry script's compose invocation, not by the source project's layout. A repo that loops `docker-compose -f <file> -p <name> up -d` over a name list can host a multi-service file as long as that filename is in the list and `-p` matches it. `depends_on` works BETWEEN services in one file; it cannot express a dependency ACROSS files.
3. Replace `build:` sections with pre-built image tags, and ship the delivery path for the tar.
4. Move every host path into the target repo's variable file and export it there — never leave host paths inline in the compose file.
5. Put the source project's runtime config files in the target's per-service source directory and have the install script copy them into the runtime config dir, matching how the target repo already initializes its other services.

Pitfall: the source project's own compose file may not parse standalone. A variable with no default (typically a host model dir) makes `docker compose build` fail with `1 error(s) decoding` before any build starts. Supply a placeholder for variables that only affect runtime mounts.

Pitfall: check whether the commits you need exist on the SOURCE's remote before cloning to build. `git log origin/<branch>..HEAD` lists unpushed commits; if the feature being ported lives only there, a fresh clone yields images missing that feature. Build from the local checkout, then verify the artifact actually contains the feature.

See `references/compose-stack-migration.md` for the full recipe including image bundling and the tar round-trip verification.

## 12. Version-specific compose features — check the target before designing around them

`depends_on.condition: service_healthy` and `deploy.resources.reservations.devices.device_ids` are Compose v2 features. Before restructuring a stack to avoid them (e.g. hand-rolling a staged start script that polls health), find out what compose version the TARGET machine runs and test that version directly. Building a workaround for a constraint that may not exist is wasted complexity that later has to be removed.

Test a specific compose version without replacing the system install — download the standalone binary and invoke it by explicit path:

```bash
curl -fsSL -o /tmp/dc-<ver> https://github.com/docker/compose/releases/download/v<ver>/docker-compose-linux-x86_64
chmod +x /tmp/dc-<ver> && /tmp/dc-<ver> version
```

A `version: '3'` file plus `depends_on.condition` parses under Compose v2 (only a deprecation warning about the obsolete `version` key). Compose v1 rejects it outright.

## 13. GPU co-location — pin the card, don't reserve a count

`deploy.resources.reservations.devices` has two forms with different meanings:

- `count: 1` — reserve one whole device exclusively
- `device_ids: ["1"]` — pin to a specific physical card

Two GPU services meant to share one card must BOTH use `device_ids` with the same id; a `count: 1` sibling takes a card exclusively and the pair cannot run together. When the deployment already co-locates two model servers on one card, memory is the shared budget — control it with the serving backend's own allocation knob (e.g. vLLM's `gpu-memory-utilization`) and verify the combined peak leaves headroom before shipping.

Before reporting a GPU conflict as a blocker, check the existing deployment records and the running containers' actual `device_ids` — a working co-located setup usually already encodes the answer, and the mismatch is often just the `count:` vs `device_ids:` form in the config you are editing.

## 14. Two implementations of one service — separate address keys, not a toggle

Two services exposing the same API contract can share one address key or get one each. If different consumers should call different implementations SIMULTANEOUSLY (both running, business-split by scenario), register both addresses as separate keys in the global config. Do NOT write a toggle script that rewrites the one shared key: the implementations are meant to run at the same time, so there is nothing to toggle, and the script would wrongly mutate global config.

The consumer code that reads the new key is a separate change in a separate repo — land the config key first, and state plainly which consumer still needs updating.

Pitfall: the key name is a CONTRACT with the consumer's source code, not a naming choice you make on the deploy side. Grep the consumer repo for the literal key it looks up (`get_url_client('<KEY>')`, `os.environ['<KEY>']`, a config constant) and use that exact spelling. An invented near-synonym (`PADDLEOCR_SERVING` vs the consumer's `PADDLE_OCR_URL`) parses fine in the JSON, ships fine, and fails at request time with a KeyError — the config is only read when the service handles a request, so nothing catches it at deploy time. Verify by reading both sides' code, and check that the consumer's environment selection actually reaches the config block you edited: a key placed under one environment's block is invisible to another.

## 15. Config directory conventions — follow the target repo's, don't invent

Deploy-config repos split config by scope: one directory for global/app-wide config read directly by every service, one directory per service for files initialized into a runtime directory during install. Learn the split from the repo's EXISTING services and place new files accordingly — including directories that look like they belong at the package root.

Pitfall: creating a second copy of a global config file with a variant suffix (e.g. `<name>.<variant>.unify`) to hold one service's alternate values. Global config is global — a variant file is dead weight nothing reads, and it drifts out of sync. Alternate values belong as additional KEYS inside the one global file.

Pitfall: an "install" script that copies the packaged config over the live config will silently undo any runtime edit made to the live copy. When a script's whole purpose is changing a live value, write it to the packaged source AND the live copy, or the next install/upgrade reverts it.

## Repo notes

Per-repo details (env tiers, profile lists) live in
`references/weknora-compose.md` for the WeKnora checkout.

The 1data/OCR private-deployment config repo (`ai/ocr/automation_deploy_idp`,
per-customer branches) is documented in
`references/idp-private-deploy-repo.md`: the `idp.sh` call chain, how
`IDP_CONF` is created, and the two-`unifyConfig.unify` drift problem.

When the change also spans a consuming service that lives in ANOTHER repo
(e.g. a consumer must learn to read a new address key), the branch-porting
workflow is in the `release-branch-feature-porting` skill: how to scope a
feature to a file set, why new files port verbatim but modified files do
not, and how to verify the config-key contract against the consumer's source.
