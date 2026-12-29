#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE="$SCRIPT_DIR/../runtime/gfx803_hip_rocr_telemetry.c"
BUILD_DIR="${GFX803_RUNTIME_BUILD_DIR:-${XDG_RUNTIME_DIR:-/tmp}/gfx803-runtime}"
OUTPUT="${GFX803_HIP_ROCR_TELEMETRY_LIB:-$BUILD_DIR/libgfx803_hip_rocr_telemetry.so}"

if [[ ! -f "$SOURCE" ]]; then
  echo "HIP/ROCr telemetry source missing: $SOURCE" >&2
  exit 3
fi

mkdir -p "$BUILD_DIR" "$(dirname "$OUTPUT")"
if [[ ! -f "$OUTPUT" || "$SOURCE" -nt "$OUTPUT" ]]; then
  CC_BIN="${CC:-cc}"
  "$CC_BIN" -shared -fPIC -O2 -Wall -Wextra \
    -o "$OUTPUT" "$SOURCE" -ldl -pthread
fi

test -s "$OUTPUT"
printf '%s\n' "$OUTPUT"
