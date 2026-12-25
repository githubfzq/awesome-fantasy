#!/usr/bin/env bash
# List magpie's models grouped by vendor, or filter one vendor's models.
#
#   magpie-vendor.sh                 # vendor -> model count
#   magpie-vendor.sh vllm-deploy     # every model of one vendor (id + display name)
#   magpie-vendor.sh vllm-deploy --chat   # only chat-pickable models (no decide/draw)
#
# Reads the refreshed remote-magpie catalog cache. Run `magpie sync` first to refresh it.
set -uo pipefail

CACHE="${MAGPIE_REMOTE_CACHE:-$HOME/.cache/magpie/models/remote-magpie.json}"

vendor="${1:-}"
mode="${2:-}"

if [ ! -f "$CACHE" ]; then
  echo "cache not found: $CACHE — run 'magpie sync' first" >&2
  exit 1
fi

if [ -z "$vendor" ]; then
  jq -r '.models[].ID | split("/")[0]' "$CACHE" \
    | sort | uniq -c | sort -rn | awk '{printf "%-16s %s\n", $2, $1}'
  exit 0
fi

if [ "$mode" = "--chat" ]; then
  jq -r --arg v "$vendor" '
    .models[]
    | select(.ID | startswith($v + "/"))
    | select((.Decides // false) == false and (.Draws // false) == false)
    | .ID' "$CACHE"
else
  jq -r --arg v "$vendor" '
    .models[]
    | select(.ID | startswith($v + "/"))
    | "\(.ID)\t\(.Name)"' "$CACHE"
fi