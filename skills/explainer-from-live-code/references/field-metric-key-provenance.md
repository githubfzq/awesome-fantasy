# Where does this metric key come from?

Recipe for questions of the shape "the comparison page shows field X / shows N more
keys than the other experiment / why is one side 数据不可用?". The answer lives in
the *gold* side of the score records, not in the config the reader suspects.

## 1. Find the aggregation that mints the keys

`daxllm/evaluation/visualize/compare_tables.py::aggregate_field_accuracy` walks each
score record and keys the aggregate by:

- kv: the gold row's `field_cn`
- items: `"{items_name} · {column}"`

`field_matrix` takes the union of keys across experiments; a missing side is `None`
and renders as 数据不可用 (`format_accuracy_cell` / `UNAVAILABLE`). So a key that
exists in one arm only is a *key-set* difference, not a score difference.

## 2. Read the per-arm key sets straight from the records

```python
import json, collections
c = collections.Counter()
for line in open("<root>/<scene>/records.jsonl"):
    r = json.loads(line)
    task = r["gold_source"]["canonical_task"]
    for f in r["gold"]["results"]["kv_fields"]:
        c[(task, f["field_cn"])] += 1
```

Also count non-empty values per key — the `kvNonEmptyAccuracy.<key>` breakdown only
lists keys that had at least one non-empty gold value, so a key can look "new" in
one arm simply because one document filled it in.

To re-run the aggregation yourself against one arm:

```bash
cd <worktree>
UV_PROJECT_ENVIRONMENT=.idp2-venv uv run --no-sync --extra formats python -c "
import json
from daxllm.evaluation.visualize.compare_tables import aggregate_field_accuracy
recs=[json.loads(l) for l in open('<root>/<scene>/records.jsonl') if l.strip()]
print(aggregate_field_accuracy(recs))"
```

## 3. Trace a key to its origin

The key text comes from the **platform annotation's raw `field_cn`**, per canonical
task:

- `data/idp_studio/annotations/<scene>/<task>/*.zip` — one JSON document each;
  `results.kv_fields[].field_cn` and `results.items_fields[].fields[].field_cn`.
- The task name is what splits the key space: two canonical tasks of the same scene
  can use different Chinese field names for the same concept.

## 4. Find the alias table and where it actually applies

`conf/datasets/sharegpt_field_mapping.yaml` holds `kv_aliases` / `column_aliases`
per scene, mapping raw annotation names onto the standard target keys. It applies at:

- build time — `daxllm/datasets/sharegpt.py::_normalize_field_name` rewrites the
  target key, so training data and `conf/datasets/standard_fields.yaml` use the
  standard names;
- prediction lookup — `daxllm/evaluation/normalize.py::_lookup_prediction` tries
  the gold key first, then the alias, so a model trained on the standard key still
  matches a gold row keyed by the raw name.

It does **not** apply to gold normalization (`normalize_gold_results` keeps
`field_cn` verbatim). Consequence: synonymous keys stay separate rows in every
field-level view, and an older experiment that did not include that canonical task
simply has no such row → 数据不可用.

## 5. Answer shape

Name the origin (raw platform key of task T), the normalization the repo does
(alias table entry), the standard key training used, and the concrete reason the
other arm shows 数据不可用 (that arm's gold never contained the raw key). State
whether a same-concept comparison across arms is possible today — it is not, until
gold normalization also collapses aliases.
