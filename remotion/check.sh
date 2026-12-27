#!/usr/bin/env bash
# Renders frames across the whole timeline for each test case, so a layout or timing bug fails here
# instead of in the daily run. Usage: bash check.sh [--browser-executable=/path/to/chrome]
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p out/check
for props in test-props/*.json; do
  name=$(basename "$props" .json)
  for frame in 0 45 100 160 220 280 -1; do  # -1 is the last frame; every case is longer than 280 frames
    npx remotion still src/index.ts DealShort "out/check/${name}-${frame}.png" --props="$props" --frame="$frame" --log=error "$@" \
      || { echo "FAILED: $name at frame $frame"; exit 1; }
  done
  echo "ok: $name"
done
