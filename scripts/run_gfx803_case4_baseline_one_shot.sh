#!/usr/bin/env bash
# Deliberately reproduce original TopK case 4 without ROCprof interception.
#
# This wrapper is intentionally small: all arming, exact-runtime validation,
# durable journal capture, timeout and no-retry/no-reset policy remain in the
# Python harness.  A fresh KFD bpftrace log is still mandatory; removing
# ROCprof must not also remove the only live recovery-return evidence.
set -euo pipefail

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)

for arg in "$@"; do
  case "$arg" in
    --mode|--mode=*|--rocprof|--rocprof=*)
      printf '%s\n' "This wrapper is baseline-only; do not supply $arg." >&2
      exit 2
      ;;
  esac
done

exec python3 "$script_dir/gfx803_one_shot_repro_capture.py" --mode baseline "$@"
