#!/usr/bin/env bash
# Source from every repository-native HIP/ROCr launcher.
set -euo pipefail

gfx803_native_hip_prepare() {
  local workload="$1"
  local script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  local runtime_dir="${GFX803_RUNTIME_SESSION_DIR:-${XDG_RUNTIME_DIR:-/tmp}/gfx803-runtime}"
  local session="${GFX803_RUNTIME_SESSION_ID:-$$}"
  export GFX803_TELEMETRY_STATE="${GFX803_TELEMETRY_STATE:-$runtime_dir/telemetry-$session.json}"
  export GFX803_HIP_ROCR_TELEMETRY_LIB="${GFX803_HIP_ROCR_TELEMETRY_LIB:-$runtime_dir/libgfx803_hip_rocr_telemetry.so}"
  export GFX803_MAX_PENDING_DISPATCHES="${GFX803_MAX_PENDING_DISPATCHES:-2}"
  export GFX803_MAX_PENDING_COPIES="${GFX803_MAX_PENDING_COPIES:-1}"
  export GFX803_MIN_VRAM_FREE_BYTES="${GFX803_MIN_VRAM_FREE_BYTES:-1073741824}"
  export GFX803_MIN_GTT_FREE_BYTES="${GFX803_MIN_GTT_FREE_BYTES:-536870912}"

  "$script_dir/gfx803_native_hip_launch_gate.sh" --workload "$workload"
  export LD_PRELOAD="$GFX803_HIP_ROCR_TELEMETRY_LIB${LD_PRELOAD:+:$LD_PRELOAD}"
}
