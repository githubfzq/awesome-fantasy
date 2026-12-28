# "What is this artifact/sample, and who authorized it?"

For questions of the form *"the workspace produced N samples — what are they, and which
requirement/plan clause is the basis? (give absolute doc paths)"*. The answer needs four
layers, each verified separately: what the artifact **is**, the **rule** that produced its
size, the **document clause** that authorized that rule, and the current **gate state**.

## 1. Do not grep the docs for the digit

Search the artifact namespace first, not prose:

```bash
ls -la --time-style=long-iso <wt>/data/<lane>/stats/ <wt>/data/<lane>/
git -C <wt> status --porcelain | head -60     # which lane files are new/modified
```

A headline number usually *is* a JSON list length or a counter field
(`rows`, `*_count`, `len(jsonl)`), so `wc -l` / a key dump finds it in one step. Grepping
docs for the raw digit returns unrelated matches (a `spur=31` counter in another lane's
ideation doc reads exactly like "31 sampled documents") and sends you down the wrong
experiment. Grep docs by *concept* (`候选池`, `抽样`, `复核`, the stage name) instead.

## 2. Trace artifact -> producing code via dvc.yaml

The stage that owns the path is the shortest route to the code:

```bash
grep -n '<artifact-file-name>' <wt>/dvc.yaml         # stage name + its cmd
grep -rn 'def <fn>' <wt>/daxllm/                    # the producer
```

Read the producer's docstring and its quota constants — they are the real spec, and they
are what the doc clause was implemented as. Cross-check the two; if code and plan
disagree, that discrepancy is the finding to report.

## 3. Re-derive the count from the recorded protocol inputs

Never explain an odd number by narrative. Re-run the selection logic against the
artifact's own recorded inputs (seed, quota, feature map) in a throwaway script. Run such
probes with the repo's own interpreter (`uv run --no-sync` plus `PYTHONPATH=$PWD`, or the
lane venv) — system `python3` lacks the project deps; when only a one-line pure helper is
needed, copy its formula and cite the source `path:line` you read it from instead.

```python
selected = set(random.Random(seed).sample(sorted(roots), quota))
covered  = set().union(*(features[r] for r in selected))
for f in sorted(present - covered):            # forced coverage adds
    selected.add(next(r for r in sorted(roots) if f in features[r]))
```

Deterministic review/human-audit samples combine a fixed random draw **plus** one forced
example per uncovered stratum, and several sections are then **unioned** — so `30 + 21`
dedupe to `31` unique documents. Reproduce the arithmetic and report each section's size,
the overlap, and which stratum forced the extra row. Also report *why* a stratum was
missing from the random draw (a rare feature: e.g. 5 of 110 rows carry it).

## 3b. Chain the funnel when the question is "where did these N come from"

A pool count is the *last* step of a chain. Report every step with its own number and the
field or counter that proves it, so the reader can see which gate did the cutting:

1. **Input census** — group the source population by its reason/label field, since the
   considered set is usually one reason value, not the whole file:
   `Counter(tuple(r['reject_reasons']) for r in rows)`. Count rows *and* distinct ids.
2. **Per-record gates** — the producer report usually carries `considered_*`, `eligible_*`
   and a per-item failure list. `Counter(x['reason'] for x in failed)` names the gate that
   actually fired; zero failures on the other gates is itself a finding (structure/value
   checks passed, only the semantic gate cut).
3. **Dedup rule** — read the recorded rule field (e.g. `first_rollout_per_source`) and the
   selection sort key in the producer, then state the surviving per-unit distribution.
4. **Thresholds** — quote the numeric gate constants from code (`version`, containment or
   IoU thresholds, per-doc caps) with `path:line`, and the conf/s params that set them.

Pitfall: **a record-level drop list is not a document-level exit list.** `docs_total −
docs_touched_by_failures` is wrong, because a unit can lose some of its records and still
qualify through others. Group counts per unit before and after, then derive
"units with zero survivors" — that is the number to publish.

Pitfall: **verify the identity transform before crediting dedup.** Check whether the ids
even differ under the root function (`sum(1 for i in ids if i != root(i))`) before claiming
the count fell because records collapsed onto shared roots. When ids carry no split suffix,
dedup removed nothing and the cut came entirely from the eligibility gates.

Pitfall: **one helper can gate two stages with opposite polarity.** A lane often reuses the
same structure/value check twice: the input-candidate gate requires the defect to be present
(it is what the next round must fix, e.g. `wrong > 0`), while the pool-admission gate requires
it absent (`evaluate_retention(..., max_wrong_anchor_ratio=0.0)` vs the filter's `0.10`). Read
each call site's arguments and name the stage in every sentence, or the funnel reads as
self-contradictory when you explain it.

Pitfall: **resolve counted words from code enums, not prose.** For "what do 两分支 / 三组 /
two arms mean", read the CLI choices and arm tuples
(`grep -rn "choices=('resample'" daxllm/`), then state which counted set the term excludes — a
generation-arm pair is not the three training arms, and only the generation arms carry the
shared admission standard.

Pitfall: **isolation and coverage claims need their own set arithmetic** — intersect the
pool's roots with the registered eval roots and report the intersection size (0 = isolated),
and derive the drop count as `total_units − surviving_units` rather than asserting it.

## 3c. Re-read before re-quoting

Do not reuse a number from an earlier turn's output — a result that was truncated or streamed
to a file is not evidence of a key's existence. When a follow-up question targets a figure
already stated, dump that artifact's keys again in the current turn and answer from the fresh
read. If the earlier figure was wrong, open the reply with a short correction section naming
what the file actually holds and where the real number lives; a correction costs one line,
an unverified repeated figure costs the whole report's credibility.

## 4. Cite the authorizing document clause, by path:line

```bash
head -15 <docs>/plans/<lane>-plan.md      # origin: + product_contract_source: give the lineage
grep -nE 'KTD[0-9]+\.' <plan>             # numbered contracts hold the numeric rules
grep -rln '候选池|复核' <docs>/plans <docs>/brainstorms <docs>/ideation
```

`docs/plans`, `docs/brainstorms`, `docs/ideation`, `docs/solutions` in a daxllm worktree are
**symlinks** into the shared docs store — `find`/`grep` inside them need `-L` or the resolved
target path, and the answer must quote the resolved absolute path, not the symlink.
Front-matter `origin:` points at the ideation doc and `product_contract_source:` at the
requirements lineage; cite the requirements doc, the plan clause, and the run report that
recorded the actual number, each with `path:line`.

## 5. Report the gate state, not just the artifact's existence

An artifact existing does not mean the stage passed. Dump the decision/signature fields and
count what is filled:

```python
filled = sum(1 for r in d['decisions'] if r['decision'])   # 0 => still blocked
print(d['human_review_complete'], d['signature']['reviewer'])
```

State plainly which downstream stage the missing sign-off blocks and who owes it. Separate
sub-populations that *are* complete (e.g. an auto-populated localization review) from the
pending ones, so the user is not told everything is unsigned.

## Answer shape

1. What the samples are (one sentence + the artifact's own `purpose` field).
2. A small table: section -> random quota -> forced coverage adds -> actual -> overlap/union.
3. Basis: requirements doc, plan clause, run report — absolute `path:line` each.
4. Code + DVC stage: `path:line` for the producer and the stage owning the output.
5. Gate state: what is filled, what is pending, what it blocks, who must act.
