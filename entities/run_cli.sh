#!/usr/bin/env bash
# Answer every request in data/raw/entities/RUN/req/ that has no reply yet, 25 in parallel.
# Usage: entities/run_cli.sh RUN [SUBDIR_REQ SUBDIR_REP]
set -uo pipefail
cd "$(dirname "$0")/.."
B=data/raw/entities/$1; RQ=${2:-req}; RP=${3:-rep}
mkdir -p "$B/$RP"
ls "$B/$RQ"/*.txt | while read f; do n=$(basename "$f" .txt); [ -s "$B/$RP/$n.json" ] || echo "$n"; done |
  xargs -P 25 -I{} sh -c "qgraph/encode_cli.sh $B/$RQ/{}.txt $B/$RP/{}.json $B/usage.jsonl >/dev/null 2>&1 || echo fail {}"
echo done $(ls "$B/$RP" | wc -l) / $(ls "$B/$RQ" | wc -l)
