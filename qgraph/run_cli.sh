#!/usr/bin/env bash
# Encode a whole H9 run with the CLI encoder: answer the pending request, apply it, repeat until DONE.
# Batches run one after another because each can add vocabulary the next one sees.
# Usage: INDUCE_DATASET=anes qgraph/run_cli.sh RUN
set -euo pipefail
RUN=$1; DS=${INDUCE_DATASET:-bes}
X=/tmp/claude-0/h9_${DS}_run$RUN
cd "$(dirname "$0")/.."
while true; do
  REQ=$(ls "$X"/request_*.txt 2>/dev/null | sort | tail -1)
  N=$(basename "$REQ" .txt | cut -d_ -f2)
  if [ ! -f "$X/reply_$N.json" ]; then
    qgraph/encode_cli.sh "$REQ" "$X/reply_$N.json" "$X/usage.jsonl"
  fi
  OUT=$(qgraph/pilot_step.sh "$RUN" "$N")
  echo "$OUT" | tail -1
  if echo "$OUT" | grep -q '^DONE'; then break; fi
done
