# Auditing a DVC experiment: what data did it actually use?

Answers questions like "for experiment X, how many training/test samples per scene
were there *before* sampling". The number only means something once you know which
artifact holds it — and several artifacts hold similar-looking counts.

## 1. Resolve the experiment name to a commit

```bash
cd <worktree>
uv run --no-sync dvc exp list          # "<exp-name>:" then the sha under it
```

The sha is the commit that holds that experiment's `dvc.lock` and config snapshot.
`dvc exp show` takes `--rev <sha>`, not a positional sha.

## 2. Read the lock *at that commit*, not in the workspace

```bash
git show <sha>:dvc.lock | sed -n '/^  <stage>:/,/^  [a-z]/p'
```

Each stage lists `deps` (input paths + md5) and `outs` (produced paths + md5). The
`deps` of the data stage tell you which dataset files fed the run; the `outs` tell
you which files were produced. Directory outs carry a `.dir` hash.

## 3. Confirm the workspace still holds that experiment's data

The worktree may have been rebuilt after the experiment was committed. Compare the
lock's hash with the file on disk before quoting counts:

```bash
md5sum data/datasets/image/<scene>.json            # vs the dep md5 in the lock
git show <sha>:dvc.lock | grep -A3 'path: data/datasets/<dir>$'   # dir hash
uv run --no-sync dvc status <dir>                  # "up to date" confirms it
```

If the hashes disagree, the current files belong to a later pipeline; quote the
commit's lock and say the workspace moved on.

### Recovering the superseded artifacts from the DVC cache

The historical files are usually still on disk in the DVC cache, addressed by the
md5 the lock records. Find the cache root and the file's addressable path:

```bash
uv run --no-sync dvc cache dir                     # e.g. /data/cache/dvc
ls <cache>/files/md5/<first2>/<rest38>             # split the md5 after 2 chars
```

So `md5: 96e7940f8caecc2b5f5230ab46375088` lives at
`<cache>/files/md5/96/e7940f8caecc2b5f5230ab46375088`. Copy it out, or point a
tool straight at it, to read the metrics/records a superseded experiment actually
produced — the reliable way to compare a finished experiment against a baseline
after the worktree has been rebuilt for the next iteration.

### Comparing two arms: the gold guard

Comparing arms is only meaningful on a shared gold. The compare command refuses
and reports differing gold records when the two arms scored different annotation
sets — treat that message as a finding, not a failure: the arms' evaluation sets
differ, so a metric delta between them is not a like-for-like delta.

Invoke the CLI through the project environment and the extra that carries its
dependencies, or the import of the config module fails on a missing dependency:

```bash
UV_PROJECT_ENVIRONMENT=.idp2-venv uv run --no-sync --extra formats \
  python -m daxllm.cli eval compare --run <name>=<root> --run <name2>=<root2> \
  --scene <scene> --output <report.json>
```

Each `--run` root must contain `<scene>/records.jsonl`. The same environment is
what a throwaway aggregation script must use to import
`daxllm.evaluation.visualize.compare_tables`.

## 4. Know which file holds which count

For the VL image pipeline the same directory holds four different counts for the
same scene. They answer different questions:

| File | Meaning |
|---|---|
| `data/datasets/image/<scene>.json` | built dataset, all documents for the scene |
| `data/datasets/image/<scene>_eval.json` | the evaluation snapshot (this is the test set) |
| `data/datasets/image_train/<scene>_train.json` | train split after dedup, before token prescan |
| `data/datasets/image_train/<scene>_train_sft.json` | train split after the token-budget drop — **this is the pre-sampling training pool** |
| `data/datasets/image_train/<scene>_eval_sft.json` | small fixed validation subset (checkpoint selection only, e.g. 32/scene) |
| `data/datasets/image_train/train_sft.json` | the **post-sampling** mixture actually fed to training |

"Before sampling" = the per-scene `*_train_sft.json` counts. "What training read" =
`train_sft.json`.

The token-budget drop is recorded per scene in
`data/reports/vl_optical/image_token_prescan.json` (`n` / `kept` / `dropped`).

## 5. The sampling step is in the data config, not the code path you may expect

`conf/datasets/clean_image.yaml` carries `training_focus_scene` and
`training_replay_n`; the mixing rule lives in
`daxllm/datasets/prescan.py::_focused_training_records` (keep all focus-scene
records, sample `replay_n` from the other scenes with a fixed seed, then write
`train_sft.json`).

Recover the composition of the mixture from the artifacts, not from the config:

```python
# map every mixed record id back to the scene it came from
id2scene = {r["id"]: s for s in scenes
            for r in json.load(open(f"{dir}/{s}_train_sft.json"))}
counts = Counter(id2scene[r["id"]] for r in json.load(open(f"{dir}/train_sft.json")))
```

## 6. Check whether the experiment retrained at all

A later experiment in the same lane often changes only one stage and reuses the
previous adapter. Diff the two experiment commits:

```bash
git diff <prev-exp-sha> <exp-sha> --stat
```

If the diff touches only the scoring/normalisation code and `dvc.lock`, the
experiment reused the earlier training data and adapter. Say so explicitly — the
"training set of experiment N" is then the training set of the iteration that
actually trained, not something N recomputed.
