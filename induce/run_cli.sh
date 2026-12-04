#!/usr/bin/env bash
# Run a whole H8 build with the CLI encoder (plan section 12): stage the next request, answer it with one tool-less
# Haiku call, apply it, repeat until DONE. Requests run one after another because each can change the codebook.
# Usage: INDUCE_DATASET=bes induce/run_cli.sh RUN
set -euo pipefail
cd "$(dirname "$0")/.."
RUN=$1; DS=${INDUCE_DATASET:-bes}
if [ "$DS" = bes ]; then D=data/raw/induce; else D=data/raw/induce_$DS; fi
X=/tmp/claude-0/h8_${DS}_run$RUN; mkdir -p "$X" "$D/run_$RUN/replies"
while true; do
  NEXT=$(python3 -m induce.build next --run "$RUN")
  if [ "$NEXT" = DONE ]; then echo DONE; python3 -m induce.build status --run "$RUN" | head -1; break; fi
  N=$(basename "$NEXT" .txt)
  if [ ! -f "$X/reply_$N.json" ]; then qgraph/encode_cli.sh "$NEXT" "$X/reply_$N.json" "$X/usage.jsonl"; fi
  cp "$X/reply_$N.json" "$D/run_$RUN/replies/$N.json"
  echo "$N $(python3 -m induce.build apply --run "$RUN" "$D/run_$RUN/replies/$N.json")"
done
