#!/bin/bash
# Usage: scripts/stills.sh <format> <outdir> frames...  Renders stills and a contact sheet.
set -e
# Expects <project>/scripts/ and the Remotion project in <project>/video.
cd "$(dirname "$0")/../video"
fmt=$1; out=$2; shift 2
mkdir -p "$out"
for fr in "$@"; do npx remotion still src/index.ts "${COMP_PREFIX:-Video}-$fmt" "$out/$fmt-$fr.png" --frame=$fr --log=error >/dev/null; done
