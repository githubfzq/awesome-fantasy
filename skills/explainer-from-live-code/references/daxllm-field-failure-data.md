# Field-level failure analysis from score records + train gold

Recipe for questions of the shape "解释这个损失机制 / 用具体数据示例说明
spur、口径一致性" — grounding a field-level claim in the actual eval score
records and training gold instead of quoting the ideation doc's numbers.
Read-only aggregation over existing artifacts; never rerun GPU scoring for
an explanation.

## Artifacts

- Per-doc score records: `data/evaluation/score/<input_format>/<scene>/records.jsonl`
  (`input_format` e.g. `coord_token`), plus `metrics.json`/`summary.json` for totals.
- Cleaned per-scene dataset: `data/datasets_cleaned/<scene>.json` — contains BOTH
  train and eval samples; train = ids not in the records' `file_id` set.

## records.jsonl shape pitfalls

- `gold` / `prediction` / `geometry` may be stored as **Python repr strings**, not
  JSON objects — parse defensively:
  `def load(p): return ast.literal_eval(p) if isinstance(p, str) else p`.
- Skip `status != 'scored'` rows.
- Items table: `gold['results']['items_fields'][i]['value'] == {'head': [col…],
  'data': [[cell…], …]}`, cell = `{value, block_ids, bbox, page}`; `field_cn`/`field_en`
  live on `head` entries.
- `geometry['items_fields'][i]['cells']` is flattened row-major (`idx = ri*ncol + ci`),
  and its status vocabulary is only `{hit, miss, not_applicable, oob}` — geometry
  status is **anchor/IoU state, not a value classification**. There is no `spur`
  status there; do not go looking for one.

## Value-level failure taxonomy (recompute from the two value matrices)

Per column, per row index, compare gold cell vs prediction cell (`None` row =
prediction had fewer rows — that is the missE row-cascade class):

| gold | prediction | class |
|---|---|---|
| empty | non-empty | **spur** (空列被填) |
| non-empty | empty/row gone | 漏提 empty / missE |
| empty | empty | EMPTY_MATCH — scores free, not a loss |
| non-empty | non-empty, equal after `re.sub(r'[\s，,。;；:：()（）/\\\-_.、]','',v).upper()` | correct |
| … | pred ⊂ gold | shorter (截断) |
| … | gold ⊂ pred | longer |
| … | else | 真值错 |

Sanity-check the recomputed totals against the ideation/plan doc numbers (e.g. the
箱单 原产国 spur/value-error split) before citing them — a mismatch means your
alignment assumption is wrong, not the doc.

## Train-gold target shape (口径 audits)

`datasets_cleaned/<scene>.json` samples: `id`, `system`, `schema_hash`, and
`conversations` (also a repr string) → `[{'from':'human',…},{'from':'gpt',…}]`.
The assistant target is compact JSON with Chinese keys; the item table lives under
`商品明细` as a list of row dicts. **Empty cells are omitted keys** — `row.get(col)`
is None both for "column not annotated for this row" and for "annotated empty";
for fill-rate audits treat a missing key as empty. The human-side input for coord
formats embeds cell texts like `<fcel>[#28 p0r3c1] China<nl>` — regex over it to
detect "fillable text exists in source".

## 填/不填口径 audit (proving a coin-flip decision boundary)

To show a column's spur losses are a gold-convention problem rather than a model
capability problem, cross-tabulate over train docs:

1. Document-level fill pattern per target column: 全空 / 混填 / 全填 counts. A strong
   bimodal 全空 vs 全填 split with almost no 混填 means each annotator run was
   self-consistent per doc but the rule flips across docs.
2. Gold-filled × source-has-fillable-text 2×2 (regex on the human input). The
   「判空但源里有可填文本」cell vs the「有填且源里有」cell is the contradiction count
   the model averages over — this is the "加量不收敛" evidence.
3. Pair it with the eval-side evidence 「值错=0 而 spur>0」: if every cell the model
   chose to fill was filled correctly, the loss is purely the fill/no-fill decision,
   and the fix lever is gold convention or boundary hard cases, not more volume.

Only use train-side signals for these audits (eval leakage rule); eval records are
for measuring the failure, train gold for explaining its origin.