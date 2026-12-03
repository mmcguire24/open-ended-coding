#!/usr/bin/env bash
# Fetch the Mellon et al. (2024) replication package (Harvard Dataverse doi:10.7910/DVN/8H0WTT, CC0)
# and extract only the small processed files needed by analysis/bes_mii_prevalence.py.
# Needs network access to dataverse.harvard.edu and dvn-cloud.s3.amazonaws.com. Download is ~2 GB.
set -euo pipefail
cd "$(dirname "$0")/../data/raw"
[ -f _0replication.tar.xz ] || curl -sL --retry 3 -o _0replication.tar.xz \
  "https://dataverse.harvard.edu/api/access/datafile/8111994"
tar -xJf _0replication.tar.xz --wildcards \
  './_data/proc/overall_large_coded.rda' './_data/proc/overall_sample_coded.rda' \
  './_data/proc/unique_sample_coded.rda' './_data/proc/new_sample_coded.rda' 2>/dev/null
pip install -q pyreadr
echo "done: data/raw/_data/proc/"
