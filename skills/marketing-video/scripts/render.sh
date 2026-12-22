#!/bin/bash
# Usage: COMP_PREFIX=MyVideo scripts/render.sh <version> [formats...]
# Renders each format to a new versioned file, then normalizes loudness to -14 LUFS (social target).
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
V=$1; shift
FMTS=${@:-16x9 9x16 4x5}
cd "$ROOT/video"
for fmt in $FMTS; do
  raw="$ROOT/work/raw-$fmt-v$V.mp4"
  npx remotion render src/index.ts "${COMP_PREFIX:-Video}-$fmt" "$raw" --codec=h264 --crf=16 --audio-bitrate=320k --log=error
  ffmpeg -v error -y -i "$raw" -c:v copy -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 320k -movflags +faststart "$ROOT/out/qa-swarm-$fmt-v$V.mp4"
  echo "done $fmt"
done
