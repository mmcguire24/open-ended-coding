#!/usr/bin/env bash
# Pilot driver for sub-agent replies: apply reply_<step>.json (if given), stage the next request.
# Usage: induce/pilot_step.sh RUN [STEP_TO_APPLY] [STOP_AT]
set -euo pipefail
cd "$(dirname "$0")/.."
RUN=$1; STEP=${2:-}; STOP=${3:-500}
DS=${INDUCE_DATASET:-bes}; if [ "$DS" = bes ]; then D=data/raw/induce; X=/tmp/claude-0/h8; else D=data/raw/induce_$DS; X=/tmp/claude-0/h8_$DS; fi
mkdir -p "$X"
if [ -n "$STEP" ]; then
  mkdir -p "$D/run_$RUN/replies"; cp "$X/reply_$STEP.json" "$D/run_$RUN/replies/${STEP}.json"
  python3 -m induce.build apply --run "$RUN" "$D/run_$RUN/replies/${STEP}.json"
fi
NEXT=$(python3 -m induce.build next --run "$RUN" --stop-at "$STOP")
if [ "$NEXT" = STOP ] || [ "$NEXT" = DONE ]; then echo "$NEXT"; exit 0; fi
N=$(basename "$NEXT" | cut -d_ -f1); KIND=$(basename "$NEXT" .txt | cut -d_ -f2)
cp "$NEXT" "$X/request_$N.txt"
echo "staged $X/request_$N.txt ($KIND, $(wc -l < "$NEXT") lines)"
