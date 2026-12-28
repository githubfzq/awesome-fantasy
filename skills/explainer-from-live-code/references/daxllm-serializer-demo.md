# daxllm: minimal input for the input-format serializers

The input-format arms live in `daxllm/formats/serializers/` (`coord_token.py`,
`ison_input.py`, `otsl.py`, `ascii_art.py`, `compressed_tuple.py`) and share the
block model in `daxllm/formats/models.py` plus the cell helpers in `layout.py`.

## Minimal input that exercises every path

`DocumentBlock(block_id, value, page, bbox, metadata)`:

- prose block: `block_id`, `value`, `page`, `bbox` — no table metadata.
- table cell block: same fields plus
  `metadata={"table_id": "t1", "cell_id": "c1", "row": 0, "col": 0, "rowspan": 1, "colspan": 1}`.
  A block is part of a logical cell when `table_id`, `cell_id`, `row` and `col` are all present.
- degenerate block: omit `bbox` or `page`.

Two or three rows of three columns is enough to show cell ordering, row/col
placement, and the union-bbox rule.

## Behaviour worth demonstrating

- `coord_token` derives the position code from the **bbox center**:
  `row = floor(y_center / bin_pt)`, `col = floor(x_center / bin_pt)`, code
  `p<page>r<row>c<col>`. `bin_pt` defaults to 100; the serializer takes it as a
  constructor argument, so two bin widths on the same input show the mechanism.
  Grid codes are absolute points — no page-size normalization.
- A table cell's code comes from the **union bbox of the cell's blocks**; each block
  keeps its own `[#id]`.
- Blocks without bbox or page degrade to a bare `[#id]` anchor.
- Payload escaping (shared with OTSL): backslash → `\\`, `<` → `\<`, newline → `\n`;
  a logical cell joins its blocks' texts with a newline.
- `ison_input` writes one row per block with fixed columns
  `block_id, page, value, bbox, table_id, cell_id, row, col, rowspan, colspan`,
  the bbox as `x0,y0,x1,y1` with two decimals, and cells quoted when they contain
  whitespace or a double quote.

## Running it

```python
import sys
sys.path.insert(0, "<worktree-root>")          # the branch you are explaining
from daxllm.formats.models import DocumentBlock
from daxllm.formats.serializers.coord_token import CoordTokenSerializer
from daxllm.formats.serializers.ison_input import IsonInputSerializer

print(IsonInputSerializer().render(blocks))
print(CoordTokenSerializer().render(blocks))
print(CoordTokenSerializer(grid_bin_pt=25).render(blocks))
```

No venv is needed for the serializer module itself — it imports only the stdlib and
`daxllm.formats.models`, so a plain `python3` with `sys.path` pointed at the worktree
root is enough.

## Annotated grid overlay (for a spatial mechanism)

Text cannot show "which cell of the page this block falls in". Draw the geometry on a
real page image and label each box with its derived code.

Sources of the two inputs:

- page PNG: `data/idp_studio/page_images/<scene>/<file_id>/p<N>.png` (the same
  rendered page the model would see).
- block geometry: `data/format_ablation/parse_blocks/<scene>/<task>/<file_id>.json`.
  The file is usually a **list** of blocks with keys `block_id`, `page`, `bbox`,
  `value`; `page` is 0-based. Some copies of the same tree wrap the list in a dict
  under `data`, so normalise with
  `blocks = payload if isinstance(payload, list) else payload["data"]` before
  reading. Check both trees if a lookup misses: `data/idp_studio/parse_blocks/...`
  and `data/format_ablation/parse_blocks/...` hold the same documents under
  different task folders.

The bbox coordinate space matches the platform page PNG, not the 200-dpi render
another lane produced — pick the page image whose pixel size is consistent with the
block coordinates (max bbox ≈ page width/height), or the overlay lands off-box.

Recipe:

1. Read the blocks, pick 3–6 that sit close together (they make the collision
   visible), recompute each code with the serializer's own formula.
2. With PIL: draw the coarse grid in one colour, the fine grid in another, outline
   the selected boxes, and write `p<page>r<row>c<col>` next to each box.
3. For a full-page figure, draw the grid over the whole page. For the readable
   detail figure, crop the region, upscale it, and draw the grid in crop
   coordinates (scale the bbox coordinates by the same factor).
4. Save the PNG **outside the repo** (e.g. under the answer-me-with-html assets
   directory), embed it with `![alt](/absolute/path.png)`, and read it back with
   `vision_analyze` to confirm the labels are legible and not cropped.

Quantify the claim instead of asserting it: compute, over all blocks of one page,
how many land in a cell shared with another block at each grid width. That table
("100pt → 84/105 shared, 25pt → 6/105") is what makes "smaller bin, more precise"
checkable.

## Where measured numbers come from

- Per-scene metrics: `data/evaluation/score/<format>/<scene>/metrics.json`
  (`summary.json` holds counts only).
- Experiment conclusions and caveats: the executed-record section of the plan doc
  under `docs/plans/`, and the format spec under `docs/formats/` (specs describe the
  format; plans carry the numbers).
