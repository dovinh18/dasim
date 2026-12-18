#!/usr/bin/env sh
# Download the raw datasets from their original (reputable) sources into data/raw.
set -e
cd "$(dirname "$0")"
mkdir -p raw && cd raw
for f in email-Eu-core.txt.gz email-Eu-core-department-labels.txt.gz ca-HepPh.txt.gz soc-Epinions1.txt.gz; do
  curl -sSfL -o "$f" "https://snap.stanford.edu/data/$f"
done
for f in netscience.zip polblogs.zip; do
  curl -sSfL -A "Mozilla/5.0" -o "$f" "http://www-personal.umich.edu/~mejn/netdata/$f"
  unzip -o -q "$f" -d "${f%.zip}"
done
