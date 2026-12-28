#!/usr/bin/env bash
# Dump magpie's Go binary strings to a file and grep them for a needle.
#
# Usage: magpie_strings_probe.sh <magpie.exe> [needle] [context_chars]
#   e.g. magpie_strings_probe.sh /mnt/d/Downloads/magpie-windows-amd64.exe "DeepSeek Harness" 200
#
# Why a script: `strings` on a ~79 MB Go binary produces hundreds of MB; grepping the
# binary inline (or with a huge inline regex) is slow and Hermes may block oversized
# inline payloads. Always redirect to a file, then grep the file.
set -euo pipefail

BIN="${1:?usage: magpie_strings_probe.sh <magpie.exe> [needle] [context_chars]}"
NEEDLE="${2:-}"
CTX="${3:-200}"
OUT="${MAGPIE_STRINGS_OUT:-/tmp/mp.strings}"

if [ ! -f "$BIN" ]; then
  echo "not a file: $BIN" >&2
  exit 1
fi

if [ ! -s "$OUT" ] || [ "$BIN" -nt "$OUT" ]; then
  echo "dumping strings from $BIN -> $OUT"
  strings -n 4 "$BIN" > "$OUT"
fi
echo "strings file: $OUT ($(wc -l < "$OUT") lines)"

if [ -n "$NEEDLE" ]; then
  # windowed match: show NEEDLE plus N chars of context on each side
  grep -o -E ".{0,${CTX}}${NEEDLE}.{0,${CTX}}" "$OUT" | sort -u | head -60
else
  grep -i -o "magpie [a-z-]\{3,\}" "$OUT" | sort -u | head -80
fi
