#!/usr/bin/env bash
# Step E checks for one finished run, with the CLI encoder: the missed-point audit of every encoded answer
# (chunks of 50) and the re-encoding of 100 answers with the vocabulary frozen. All calls run in parallel
# (they are independent); then both are applied.
# Usage: INDUCE_DATASET=anes_mip qgraph/audit_cli.sh RUN
set -euo pipefail
RUN=$1; DS=${INDUCE_DATASET:-bes}
X=/tmp/claude-0/h9_${DS}_e$RUN; mkdir -p "$X"
cd "$(dirname "$0")/.."
M=$(python3 -m qgraph.review missing-request "$RUN" --out "$X" --all)
R=$(python3 -m qgraph.review reencode-requests "$RUN" --out "$X")
for f in $M $R; do qgraph/encode_cli.sh "$f" "${f%.txt}.reply.json" "$X/usage.jsonl" > /dev/null & done
wait
python3 -m qgraph.review missing-apply "$RUN" $(for f in $M; do echo "${f%.txt}.reply.json"; done)
python3 -m qgraph.review reencode-apply "$RUN" $(for f in $R; do echo "${f%.txt}.reply.json"; done) | python3 -c "import json,sys; d=json.load(sys.stdin); print('alpha', d['alpha'], 'missing_or_invalid', d['missing_or_invalid'])"
