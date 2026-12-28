# The remote-magpie catalog on disk

The `remote-magpie` provider is a magpie gateway reached over HTTP (typically
`http://127.0.0.1:13425/v1`, see `~/.config/magpie/providers.json`). `magpie sync` fetches its
full model list and caches it locally.

## Files

| Path | Content |
|---|---|
| `~/.cache/magpie/models/remote-magpie.json` | Per-provider model list for `remote-magpie`: `{fetched, base, models, sides}` |
| `~/.cache/magpie/models.json` | Global models.dev-style catalog keyed by vendor name (does NOT contain the remote provider's live list) |
| `~/.config/magpie/providers.json` | Provider definitions (ids, base URLs, keys) — live state, do not hand-edit |

`models` and `sides[<base_url>]` hold the same list; `.models` is the convenient one.

## Model fields

- `ID` — `<vendor>/<model…>`, e.g. `vllm-deploy/vllm-sr/vela3-mini`, `openrouter/nvidia/…:free`.
  The vendor is `ID | split("/")[0]`.
- `Name` — display name plus a `· <Vendor>` suffix.
- `Provider` — empty for remote-magpie entries. Do not filter on it.
- `Decides: true` — a decision/router model (answers System One, holds no conversation):
  not pickable by agents, not in `magpie models`, not in `GET /v1/models` unless asked for.
  See the System One section below.
- `Draws: true` — an image-generation model.
- `Plain`, `Context`, `Output`, `Efforts`, `Price`, `APIs` — display/metadata.

## jq recipes

```bash
CACHE=~/.cache/magpie/models/remote-magpie.json

# vendor -> count
jq -r '.models[].ID | split("/")[0]' "$CACHE" | sort | uniq -c | sort -rn

# one vendor, all models
jq -r --arg v vllm-deploy '.models[] | select(.ID|startswith($v+"/")) | "\(.ID)\t\(.Name)"' "$CACHE"

# one vendor, chat-pickable only
jq -r --arg v vllm-deploy '.models[]
  | select(.ID|startswith($v+"/"))
  | select((.Decides//false)==false and (.Draws//false)==false)
  | .ID' "$CACHE"

# decide-side models only
jq -r '.models[] | select(.Decides==true) | .ID' "$CACHE"
```

## Gateway endpoints (same ids, chat side only)

```bash
curl -s http://127.0.0.1:13425/v1/models | jq -r '.data[].id'
curl -s http://127.0.0.1:13425/v1beta/models | jq -r '.models[].name'   # "models/<id>"
```

Query parameters on `/v1/models` (`?all=1`, `?side=decide`, `?output_modalities=decisions`) do
NOT widen the result — the chat side is what the endpoint serves.

## System One (decision models)

magpie supports System One; decision models are simply not chat models. The header that asks
for them is `X-Magpie-Deciders: 1` (its siblings: `X-Magpie-Drawers`, `X-Magpie-Videomakers`):

```bash
curl -s -H 'X-Magpie-Deciders: 1' http://127.0.0.1:3425/v1/models \\
  | jq -r '.data[] | select(.native_endpoints | index("/v1/systemone")) | .id'
```

On the remote-magpie provider, `magpie provider models remote-magpie` counts those in its
"91 exposed of 91" while `magpie models` lists only the chat ones (86) — the difference is the
decision models plus draw models.

A decision model is usable as a routing group's classifier (`magpie group set <id>
classifier=remote-magpie/<vendor>/<model>`) and is asked directly at the gateway's
`POST /v1/systemone` with `{"model": …, "state": …, "questions": …}`.

## When the user asks "which models does vendor X have?"

1. `magpie sync` (refresh).
2. Query the cache as above.
3. Report counts, ids, and whether each entry is decide/draw — a vendor with only decide models
   will look empty in `magpie models`, which surprises people.