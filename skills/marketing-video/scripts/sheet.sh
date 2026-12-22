#!/usr/bin/env bash
# Contact sheet of a cut: one frame every STEP frames (default 30 = every beat at 60 fps), 6 per row.
#   bash sheet.sh out/cut.mp4 sheet.png [STEP] [FROM] [TO]
set -euo pipefail
in="$1"; out="$2"; step="${3:-30}"; from="${4:-0}"; to="${5:-99999}"
n=$(( (to - from) / step + 1 )); rows=$(( (n + 5) / 6 )); [ "$rows" -gt 8 ] && rows=8
ffmpeg -v error -y -i "$in" -vf "select='between(n\,$from\,$to)*not(mod(n-$from\,$step))',scale=480:-1,tile=6x$rows" -frames:v 1 "$out"
echo "wrote $out"
