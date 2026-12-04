#!/usr/bin/env bash
# Apply reply NNN (if given), then write the next request to the exchange folder.
# Usage: INDUCE_DATASET=nhs qgraph/pilot_step.sh RUN [NNN]
set -euo pipefail
RUN=$1; STEP=${2:-}
DS=${INDUCE_DATASET:-bes}
D=data/raw/induce_$DS/qgraph/run_$RUN; [ "$DS" = bes ] && D=data/raw/induce/qgraph/run_$RUN
X=/tmp/claude-0/h9_${DS}_run$RUN; mkdir -p "$X"
if [ -n "$STEP" ]; then python3 -m qgraph.build apply "$RUN" "$X/reply_$STEP.json"; fi
P=$(python3 -m qgraph.build next "$RUN")
if [ "$P" = DONE ]; then echo DONE; python3 -m qgraph.build status "$RUN"; exit 0; fi
N=$(basename "$P" | cut -c1-3)
cp "$P" "$X/request_$N.txt"; echo "next: $N"
python3 -m qgraph.build status "$RUN" | tr -d '\n ' ; echo
