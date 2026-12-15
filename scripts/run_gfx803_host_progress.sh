#!/usr/bin/env bash
# Normal-operation passive sampling only; no HIP or GPU access.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:?usage: bash scripts/run_gfx803_host_progress.sh NEW_LOCAL_DIR [collector options]}"
shift
mkdir -- "$OUT"
python3 -m unittest discover -s "$ROOT/tests" -p 'test_gfx803_host_progress*.py' -v 2>&1 | tee "$OUT/tests.log"
python3 "$ROOT/scripts/gfx803_host_progress.py" --output "$OUT/host.jsonl" "$@"
python3 "$ROOT/scripts/gfx803_host_progress_join.py" --input "$OUT/host.jsonl" --output "$OUT/report.json"
printf 'Passive capture complete: %s\n' "$OUT/report.json"
