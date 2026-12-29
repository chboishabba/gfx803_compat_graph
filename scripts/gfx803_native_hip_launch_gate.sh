#!/usr/bin/env bash
# Mandatory pre-dispatch gate for the repository's native HIP/ROCr launchers.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"
POLICY="${GFX803_ADMISSION_POLICY:-$REPO_ROOT/config/gfx803_native_hip_admission_policy.json}"
WORKLOAD="unknown"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --workload) WORKLOAD="$2"; shift 2 ;;
    --device) DEVICE="$2"; shift 2 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

if [[ "${GFX803_CPU_ONLY:-0}" == "1" ]]; then
  echo "gfx803 native HIP admission: explicitly CPU-only; no GPU launch" >&2
  exit 0
fi

if [[ ! -r "$POLICY" ]]; then
  echo "gfx803 native HIP admission: policy is missing: $POLICY" >&2
  exit 3
fi

TMP_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/gfx803-admission.XXXXXX")"
cleanup() { rm -rf "$TMP_ROOT"; }
trap cleanup EXIT INT TERM

SNAPSHOT="$TMP_ROOT/snapshot.json"
RECEIPT="${GFX803_ADMISSION_RECEIPT:-}"
if [[ -z "$RECEIPT" ]]; then
  RECEIPT="$TMP_ROOT/${WORKLOAD}-admission.json"
else
  if [[ -e "$RECEIPT" ]]; then
    echo "gfx803 native HIP admission: refusing to overwrite $RECEIPT" >&2
    exit 3
  fi
  mkdir -p "$(dirname "$RECEIPT")"
fi

OBSERVE=(python3 "$SCRIPT_DIR/gfx803_native_hip_observe.py" --output "$SNAPSHOT")
if [[ -n "${DEVICE:-}" ]]; then OBSERVE+=(--device "$DEVICE"); fi
"${OBSERVE[@]}" >/dev/null

python3 "$SCRIPT_DIR/gfx803_native_hip_admission.py" \
  --snapshot "$SNAPSHOT" --policy "$POLICY" --out "$RECEIPT"

echo "gfx803 native HIP admission: admitted workload=$WORKLOAD receipt=$RECEIPT" >&2
