#!/usr/bin/env bash
# Export a .drawio file to PNG (scale 2) and SVG with a 40px border (tokens.json export.scale / padding).
#   ./render.sh examples/aws-3tier            -> examples/aws-3tier.png + .svg
#   ./render.sh path/to/figure [out-basename]
# Uses the draw.io desktop CLI (brew install --cask drawio). Without it, falls back to the
# rlespinasse/drawio-desktop-headless Docker image (Linux, CI): fonts there are Liberation Sans.
# Then check_render.py checks the SVG: exit 1 if something wasn't drawn (the PNG and SVG are kept).
set -euo pipefail
# ${extra[@]+...} below: macOS's bash 3.2 calls an empty array unbound under set -u.
src="${1%.drawio}.drawio"; out="${2:-${1%.drawio}}"
[ -f "$src" ] || { echo "no such file: $src" >&2; exit 2; }
if command -v drawio >/dev/null 2>&1; then
  for fmt in png svg; do
    extra=(); [ "$fmt" = png ] && extra=(-s 2)
    drawio -x -f "$fmt" -b 40 ${extra[@]+"${extra[@]}"} -o "$out.$fmt" "$src" 2>&1 \
      | grep -v -E 'sandbox_extension|GPU|gpu|dbus|checkForUpdates' || true
  done
else
  dir="$(cd "$(dirname "$src")" && pwd)"; base="$(basename "$src")"
  for fmt in png svg; do
    extra=(); [ "$fmt" = png ] && extra=(-s 2)
    docker run --rm --shm-size=1g -v "$dir:/data" -w /data rlespinasse/drawio-desktop-headless \
      -x -f "$fmt" -b 40 ${extra[@]+"${extra[@]}"} -o "/data/${base%.drawio}.$fmt" "/data/$base" >/dev/null 2>&1
    [ "$dir/${base%.drawio}.$fmt" = "$(cd "$(dirname "$out")" && pwd)/$(basename "$out").$fmt" ] || mv "$dir/${base%.drawio}.$fmt" "$out.$fmt"
  done
fi
ls -la "$out.png" "$out.svg"
python3 "$(dirname "$0")/check_render.py" "$src" "$out.svg"
