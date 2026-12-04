#!/usr/bin/env bash
# Frozen tagging of map + test with one codebook, end to end (plan section 12): requests, one tool-less Haiku call
# each (4 at a time; the codebook is frozen, so batches are independent), apply, one retry round, finish.
# Usage: INDUCE_DATASET=bes [INDUCE_EVAL=fresh] induce/apply_cli.sh NAME CODEBOOK [REUSE_NAME]
set -euo pipefail
cd "$(dirname "$0")/.."
NAME=$1; CB=$2; X=/tmp/claude-0/h8_apply/$NAME; mkdir -p "$X"
answer() { for f in "$@"; do r="${f%.txt}_reply.json"; [ -f "$r" ] || echo "$f"; done | \
  xargs -P 4 -I{} sh -c 'qgraph/encode_cli.sh "{}" "$(echo {} | sed s/.txt$/_reply.json/)" "'"$X"'/usage.jsonl" >/dev/null'; }
R=$(python3 -m induce.apply requests "$NAME" "$CB" "$X" ${3:-}); answer $R
python3 -m induce.apply apply "$NAME" $(for f in $R; do echo "${f%.txt}_reply.json"; done)
R2=$(python3 -m induce.apply retry "$NAME" "$X")
if [ -n "$R2" ]; then answer $R2; python3 -m induce.apply apply "$NAME" $(for f in $R2; do echo "${f%.txt}_reply.json"; done); fi
python3 -m induce.apply finish "$NAME"
