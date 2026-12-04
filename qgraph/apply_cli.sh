#!/usr/bin/env bash
# Frozen H9 encoding of map + the evaluation split with one finished run (induce plan sections 12-13): requests,
# one tool-less Haiku call each (4 at a time), apply, one retry round, finish.
# Usage: INDUCE_DATASET=bes [INDUCE_EVAL=fresh] qgraph/apply_cli.sh RUN FACET [REUSE_META [ONLY_IDS]]
set -euo pipefail
cd "$(dirname "$0")/.."
RUN=$1; FACET=$2; X=/tmp/claude-0/h9_apply/run${RUN}${INDUCE_EVAL:+_$INDUCE_EVAL}; mkdir -p "$X"
answer() { for f in "$@"; do r="${f%.txt}_reply.json"; [ -f "$r" ] || echo "$f"; done | \
  xargs -P 4 -I{} sh -c 'qgraph/encode_cli.sh "{}" "$(echo {} | sed s/.txt$/_reply.json/)" "'"$X"'/usage.jsonl" >/dev/null'; }
R=$(python3 -m qgraph.apply requests "$RUN" "$FACET" "$X" ${3:-} ${4:-}); answer $R
python3 -m qgraph.apply apply "$RUN" $(for f in $R; do echo "${f%.txt}_reply.json"; done)
R2=$(python3 -m qgraph.apply retry "$RUN" "$X")
if [ -n "$R2" ]; then answer $R2; python3 -m qgraph.apply apply "$RUN" $(for f in $R2; do echo "${f%.txt}_reply.json"; done); fi
python3 -m qgraph.apply finish "$RUN"
