#!/bin/sh
# lorascan: Copyright (c) 2026 N6RFM and lorascan contributors. MIT licence (see LICENSE).
# Authors: N6RFM; code written with the assistance of Claude (Anthropic). See AUTHORS.md.
# Compact Doppler identification of a detections log.
#   tools/ident.sh [elements-file] [detections-file]
# Set LAT / LON / ALT (metres) in the environment, e.g.  LAT=40.0 LON=-90.0 ALT=200 tools/ident.sh active.json
EL=${1:-active.json}; DET=${2:-detections.jsonl}
: "${LAT:?set LAT (degrees north)}" "${LON:?set LON (degrees east, negative for west)}" "${ALT:=0}"
HERE=$(dirname "$0")
python3 "$HERE/../identify.py" --detections "$DET" --elements "$EL" --lat "$LAT" --lon "$LON" --alt "$ALT" --top 3 2>&1 \
  | grep -v "decoded @" | grep -E "^===|deg$|caution|no candidate|catalog objects" | cut -c1-110
