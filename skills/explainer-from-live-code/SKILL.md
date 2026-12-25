---
name: explainer-from-live-code
description: "Explain a codebase mechanism with real executed examples."
version: 0.1.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [explanation, serializer, format, walkthrough, grounded, one-page]
    related_skills: [answer-me-with-html, codebase-inspection, repo-activity-audit]
---

# Explainer from live code

Use when the user asks how something in the codebase actually works, or asks for a
concrete example comparing two mechanisms ("用一个具体的示例对比说明 A 和 B 的表征原理",
"show me what this parser produces", "how do these two formats differ").

## When to Use

- "用一个具体的示例对比说明 A 和 B 的原理/表征" / "show a concrete example of X vs Y".
- "这个格式/解析器实际输出什么？" — the user wants to see the rendered result, not a description.
- Any explanation page whose core panel would otherwise be hand-written sample output.

Don't use for: a plain one-line factual answer, or a question answerable by reading one
short file with no transformation to demonstrate.

## Why

Hand-written sample output drifts from real behaviour: serializers reorder, pad,
escape and degrade in ways nobody remembers. A page whose example was typed from
memory teaches the wrong thing and the reader cannot tell. Every rendered snippet
must come from actually running the code.

## Procedure

1. **Locate the entry points.** Search for the renderer/serializer class and its
   registry; read the whole file plus the shared helpers it calls (the block/dataclass
   model, the layout or cell-aggregation helpers). Trace symbol → definition → usages
   before describing behaviour.
2. **Build the smallest synthetic input.** One unit of the model's data, expanded to
   cover three cases: the ordinary case, a table/multi-cell case, and the degenerate
   case (missing geometry). Use synthetic values with realistic shape — never real
   customer data, so the page stays safe to share.
3. **Run the real code.** Write a throwaway script in the scratch dir that imports the
   repo package from the branch under discussion, feeds the same input through every
   implementation being compared, and prints the results. Paste the real output into
   the page. Do not inline the probe as a here-document inside a shell string you
   assembled in Python: the terminator gets re-indented or followed by a redirect, so
   bash truncates the script mid-file; a nested dict-comprehension f-string in that same
   shell string breaks the same way. Anything more than one line of real Python goes in
   a file, then `python3 <script>`.
4. **Derive the rule from code, then hand-check it.** State the algorithm and trace
   one concrete value through it with arithmetic the reader can redo. Show one case
   where a parameter changes the behaviour.
5. **Ground the numbers.** Pull effect sizes from measured artifacts (metrics/summary
   json, the executed-record section of an experiment plan). Give absolute values and
   the difference, and carry over the source's caveats — a "not significant" result
   is not an "equivalent" result, and confound notes belong with the number.
6. **Add one annotated figure when the mechanism is spatial.** Text cannot show
   "which cell of the page this block falls in". Overlay the geometry on a real
   page image with PIL (grid lines at the two settings of the knob, boxes on the
   selected blocks, the derived value written next to each box), save the PNG
   outside the repo, and embed it with `![alt](/absolute/path.png)`. Read the
   figure back with `vision_analyze` before shipping it — check that the labels
   are legible, not cropped, and do not overlap the source text.
7. **Deliver as one page.** Use the `answer-me-with-html` skill for the page. Panel
   order: lead conclusion → side-by-side real output → annotated figure → mechanism
   flow → dimension table → parameter-sensitivity example → measured readouts.
   Render first, then write the terminal reply (2–3 lines, ending with the `file://`
   link).

When the user asks to *add* to a page already delivered, patch it in place
(`am patch <page>.html --panel "<title>"`) instead of re-rendering a second file,
so the reader keeps one canonical link. A patched panel re-embeds its images from
disk, so keep the asset file where it is and never delete it.

For the daxllm serializer arms (coord_token / ison_input / otsl) see
`references/daxllm-serializer-demo.md` for the minimal input recipe and the
annotated-grid-overlay recipe.

For "where does this metric key / field come from, and why does the other arm show
数据不可用" see `references/field-metric-key-provenance.md`.

For field-level failure analysis recomputed from score records (spur/漏提/值错
taxonomy, gold 填/空口径 audits) see `references/daxllm-field-failure-data.md`.

For 「X 是什么？通俗解释 + 用具体数据举例」 on a term defined inside a plan,
requirements doc, or experiment code/artifacts (a gate, a pool, a judgment, a
grouping axis, a load mode such as 开环/闭环) — the definition → code → artifact
→ concrete-record ladder, and how to label a recomputation whose caliber differs
from the doc's number — see `references/plan-term-explainer.md`. That variant is
a chat answer, no page.

## Pitfalls

- **Never hand-write the example output.** A renderer that escapes `<`, reorders
  cells, or merges blocks will differ from your memory and the page looks authoritative
  while being wrong. Run it, paste what it printed.
- **Import from the branch the question is about**, not the default checkout — the
  behaviour under discussion may exist only on that branch. Put the branch's repo root
  on `sys.path` so the code under test is the code you read.
- **Exercise the degenerate path.** The fallback branch (missing bbox → bare anchor,
  missing page → unknown label) is often the part readers most need explained.
- **A parameter-sensitivity example beats a second theory.** Showing the same input
  under two settings of the one knob proves the mechanism in one line.
- **Numbers travel with their caveats.** Paired confidence intervals, residual terms
  and attention/hardware confounds recorded next to a score are part of the score.
- **Keep the page free of private data.** Synthetic values show representation
  principle; real records leak. An annotated figure is the exception worth taking
  carefully: use a real page only when the spatial claim needs it, and put the
  figure on a document whose text is generic (a form, not a contract).
- **The overlay must be drawn from the same formula the code uses.** Recompute the
  derived value with the serializer's own rule for every box you draw, otherwise
  the figure contradicts the rendered output sitting next to it.
- **A figure the reader cannot read is worse than no figure.** Check label
  legibility and overlap before shipping.

## Verification

- [ ] Every rendered snippet came from an actual run against the branch in question.
- [ ] The algorithm was hand-traced on at least one concrete value.
- [ ] At least one parameter-sensitivity or degenerate case is shown.
- [ ] Effect sizes are cited from artifacts with their path, caveats carried over.
- [ ] Page rendered before the reply; reply is short and ends with the `file://` link.
