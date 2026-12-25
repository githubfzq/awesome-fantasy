# Explaining a plan-defined term with real numbers

Recipe for the recurring ask 「X 是什么？通俗解释，结合数据举例」 where X is a
term coined inside a daxllm plan/requirements doc (a gate, a pool, a judgment,
a grouping axis: loss-mass 判定、双种子持续错误池、模板族/批次/规则组/训练根…).
The deliverable is a chat answer, not an HTML page — no render step.

## The grounding ladder (do all four rungs, in order)

1. **Plan/requirements definition** — grep the term in `docs/plans/` +
   `docs/brainstorms/` and quote the exact clause with its **line number and
   requirement/decision ID** (R1/R2, KD1/KTD5, U1–U7, F1–F4). The user reads
   these IDs as the citation; a definition without them is not accepted.
2. **Implementation** — open the module the unit created and cite `file:line` for
   the *actual* rule: thresholds, the short-circuit order of a routing cascade,
   the key-parsing regex. The doc's prose and the code's constant disagree often
   enough that the code is the authority for numbers (e.g. a `9.0pp` figure
   quoted in prose lives in a JSON as `0.09000…` computed from a named field).
3. **Artifact readout** — pull the real numbers from the run's JSON/JSONL under
   `data/reports/…` (audit summaries, gate yaml, variance files) and from
   `params.yaml` config blocks. Give the value *and its denominator*.
4. **Concrete unit example** — 2–4 real records (file_id + field + gold value vs
   prediction value) that each illustrate one branch of the rule. Pick them to
   cover the interesting cases: the trivially-passing one, the one that looks
   like a bug but is by design, and the rejected/degenerate one.

Then close with **how the judgment routes downstream** (a small decision table:
condition → status → action) and the boundary that keeps the concept from being
over-read (e.g. an eval-side observation pool may only be used for ranking,
never for defining rules).

## When the term is an experiment-code concept, not a plan clause

Some terms the user asks about (负载模式、定价口径、车道、账本字段) are named only
by code constants and artifact keys — no plan clause to quote. Swap rung 1 for
the code:

1. **Grep the term across the experiment package and conf**, then read the
   constant and the function that implements it (`file:line` is the citation).
   The constant's literal value (e.g. `closed_loop_backlog_drain`,
   `open_loop_arrival`) tells you which measurement mode the results belong to;
   also grep the `load_mode` label and the runner functions (`run_job` vs
   `run_open_loop_job`) to see what the client actually does differently.
2. **Name the one axis that separates the pair** before any detail. For load
   modes it is *who decides when a request is sent*: client-side fixed slots
   refilled the instant one frees (throughput ceiling, no pacing) vs. an
   external Poisson arrival schedule that sends on time even when the server is
   idle (real arrival rhythm, exposes queueing). Anchor the analogy on that axis
   (柜台前一直排满 vs 顾客按自己节奏陆续到店), not on the words 开/闭环.
3. **Pull readings from each mode's own artifact** and show them as a small
   table: closed-loop sweep `summary.json` per concurrency arm (throughput
   rises then plateaus), open-loop pricing table cells per arrival tier
   (`e2e_p95`, `queue_p95` rising with the tier). Note which cells are measured
   and which are inherited from the other mode (`source=open_loop_measured` vs
   `closed_loop_inherited`) — that is how the two answers are combined into one
   decision table.
4. **Close with why both are needed**: one mode bounds server capacity, the
   other bounds user-visible delay; neither alone answers the question the
   pricing table answers.

## Capacity / water-level terms and sweep grids

When the ask is about a measured load grid (「安全水位是什么」「三档 × N 格怎么跑出来
的」), the plan's definition table is the authority for the caliber, the binding
block of the pricing table is the authority for the recorded value:

- Quote the caliber clause with its ID (e.g. `μ_safe = c_safe / mean(serving_s)`,
  pooled across scenes, **not** per-stream rate — the two differ by a concurrency
  factor and anchoring the tiers on the wrong one shifts every load by 4–6×).
- Read `binding` in the pricing table (`c_safe`, `mu_safe`, `theta_scene`, engine/
  model/dflash) and compute the tiers from it (`0.5/0.75/0.9 × mu_safe`) so the
  reader sees the arithmetic, not just three numbers.
- **Reconstruct the grid from `logs/*.log`, not from the artifact tree.** Log
  `[start] <arm> rate=… rps port=…` lines give the per-arm arrival rate and port;
  per-scene `batch_total_s` ≈ sum of `n_scene / rate` tells you the scenes were run
  sequentially each at the full tier rate (not split proportionally).
- **Cross-check the arm label against its params snapshot.** A snapshot written
  from `params.yaml` defaults can disagree with the arm directory name and the
  pricing-table cell (e.g. snapshot `concurrency: 20` vs cell `concurrency_cap: 16`).
  Report the mismatch as a caveat to verify rather than repeating the label as fact.
- **Empty `theta_scene` means no recommendation exists yet.** Cells still get
  `recommended_concurrency_cap: null` and land in `degraded_arrival_rate_tiers`;
  say the grid is measured but the accept-threshold is missing, don't imply a
  recommended cap was derived.

## Plain-language rung (the 通俗 part)

Give one everyday analogy *before* the formal definition, tied to the mechanism,
not to the word: a seed-repeated error intersection is "同一份数据换个随机种子再训
一次，两代模型都错的格子才是硬问题，换种子就变的是噪声"; a template family is
"单据的版式家族（谁家的模板）", a batch is "这批数据来自哪一次标注导出". Then
say why the two axes must be crossed independently (cross-family = business
convention, cross-batch = not one annotator's habit). Keep the analogy one or
two sentences; the numbers carry the answer.

## When the doc's number is not reproducible from artifacts

The pool counts in a requirements doc were computed by a one-off script that was
never committed. Recomputing yourself is the right move, but:

- **State your caliber and its gap explicitly** — "我按 KV 层粗算的复核（不含明细
  单元、比较器是近似的），所以数字小于官方的 3,417". Never let an approximation
  of yours sit in the same table as the doc's figure without that label.
- **Sanity-check the structural facts you can verify** — per-scene document
  counts in both arms, that the two arms share the same file_id set, that the
  threshold constant matches the config block. Those confirm the doc's setup
  even when the aggregate count can't be reproduced.
- **Report both denominators when a report carries two** (target-side share vs
  full-sequence share differ by orders of magnitude on the same quantity). Name
  which one the decision reads, and note the conclusion is unchanged under the
  other — otherwise the next reader re-derives a "contradiction".

## Pitfalls

- **Do not answer from the doc alone.** A plan sentence like "占比可忽略则触发
  探针" hides the actual threshold and the direction it applies to; the code
  holds both, and the direction is exactly where people get it backwards.
- **A term the user asks about may not exist in the plan's vocabulary.** 「训练根」
  is how the user referred to `documentRootId` / `trainDocumentRoots`; 「规则组」
  is a report key, not a plan heading. Map the spoken term to the identifier
  (`grep` the code and the artifact JSON keys), then say which name the plan
  itself uses — do not invent a definition to match the wording.
- **Short-circuit order is part of the rule.** For a routing cascade, present the
  branches in the code's evaluation order (numeric exclusion before support
  checks, copy-scope before stability) — reordered, the counts stop adding up
  and the "why is this high-frequency group not admitted" question has no answer.
- **Verify a claim about the data before asserting it.** "样本 id 都已是根形态" is
  one regex over the train file, not an inference from the schema. Cheap checks
  like this are what make the explanation citable.
- **Cite paths absolutely** (shared knowledge base behind symlinks, artifacts
  under the worktree) — see `daxllm-doc-provenance` for resolving the symlinks.
