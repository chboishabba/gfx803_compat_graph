# No-reboot Vulkan userspace correction — 14 December 2026

Operator directive: **no reboot as ordinary recovery**. Preserve the desktop
and current boot; a software lease refusal does not establish unrecoverable
hardware. A restart is only a last resort when genuinely required, not a
prerequisite for CPU builds or changing userspace runtimes.

The latest reported credit256 failure on dashiCORE 92608cd5, PID 28131,
exit -11 at resident_x369_build, repeats Paper 9's RADV +0x192966 crash
with the extracted CachyOS RADV and system LLVM 23.1. No reported kernel
GPU fault. This is a repeat userspace failure, not proof of an ABI cause or
of GPU cessation. Do not replay the mixed runtime, use system RADV as a
silent fallback, clear the lease, or run the previous TopK scope against
the different current blocked incident. The successful previous TopK
probe and its fault receipt remain historical evidence, not authorization
for this new incident.

## Build and inspect the coherent Vulkan closure (CPU only)

From the updated compatibility graph worktree:

    nix build .#gfx803-radv-closure -o result-radv
    RADV=$(readlink -f result-radv)
    cat "$RADV/share/gfx803/runtime.json"
    cat "$RADV/share/gfx803/driver-ldd.txt"
    cat "$RADV/share/gfx803/loader-ldd.txt"
    "$RADV/bin/gfx803-radv-python" -c 'import os,sys,numpy,vulkan; print(sys.executable); print(os.environ["GFX803_RADV_RUNTIME"])'

This uses the repository's existing locked nixpkgs Mesa, its own
transitive dependencies and loader, and Nix Python Vulkan bindings.
The Nix build records actual Mesa version and ELF dependency paths; it
does not assume Mesa 26.2.5 or LLVM 23.1. The wrapper clears host and ROCm
loader overrides and uses a single absolute ICD. This is a Vulkan-only
process; do not use it as a replacement for the Schaka HIP wrapper.
Nix shader tools are included, so old SPIR-V receipts must be checked
against their newly resolved compiler identities; if bytes differ,
regenerate host-only preflight before any GPU work. No Vulkan instance,
device, pipeline or submission is requested by the commands above.
Cachix publication is not part of this step.

The subsequent LILA registration must bind the actual closure manifest,
and check the loaded driver, loader, LLVM (if linked) and shared-library
mappings before pipeline construction. No mixed host libraries. A valid
closure does not alone clear the fault lease or prove the shader compiler
crash fixed. The next recovery evidence is a new passive incident record
and a reviewed same-boot workload-specific admission; no restart requested.

The Schaka reviewed-wheel CPU build remains independent. Use the existing
reviewed build and composition commands; the previous same-boot TopK scope
will refuse if its exact incident lease has been replaced. Preserve all
prior raw artifacts before any state transition.

## Current controlling execution handoff

[14 December Nix RADV credit256 and parallel Schaka delivery](GFX803_NIX_RADV_CREDIT256_HANDOFF_20261214.md) records the operator-reported physical PASS and the exact existing generation / 5 / 10 / 30 minute continuation, plus the locked Nix build shell. No routine restart, no mixed host RADV replay. Earlier blocked-readmission and first-run status is historical; preserve its evidence. Physical retirement and final reviewed-wheel acceptance remain independent.
