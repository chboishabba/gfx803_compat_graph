# GFX803 recovery floor and native HIP containment — 2026-12-30

This is the implementation continuation after the closed RCA and the two
recurrence receipts at commit `54e02603a91adff9c9548c0d566f0dcbb3062427`.

## Current cut

The two tracks remain independent:

- P0 / C1b: prevent failed KFD post-reset from being promoted as usable recovery.
- P1 / native HIP: make pre-dispatch admission apply to native HIP/ROCr clients.
- P2: bind the two historical receipts without replaying a destructive fault on the sole display GPU.

## Implemented in this continuation

### C1b CPU recovery contract

`scripts/gfx803_c1b_recovery_contract.py` is a CPU-only state-machine contract for the
recovery boundary:

- a nonzero `kfd_resume` result quarantines the device;
- partial queue-manager state is cleared;
- the reset lock is released;
- scheduler admission remains closed;
- schedulers can open only after explicit recovery qualification.

Tests: `tests/test_gfx803_c1b_recovery_contract.py`.

This is the acceptance oracle for the failure ordering. It is not a kernel patch,
does not identify the deployed amdgpu/KFD source, and does not prevent the initial
ring timeout.

### Native HIP/ROCr admission and launcher wiring

`scripts/gfx803_native_hip_admission.py` consumes an observer snapshot and denies
pre-dispatch admission unless all of the following are qualified:

- gfx803 and HIP/ROCr runtime attestation;
- an identified telemetry source;
- reserved display headroom;
- VRAM and GTT headroom;
- pending dispatch and copy depth;
- no device quarantine.

Tests: `tests/test_gfx803_native_hip_admission.py`.

The gate is now called directly by the repository's host Ollama bundle,
reference Ollama, container Ollama, and extracted PyTorch launch paths. It is
not a separately optional wrapper in those paths. The observer reads amdgpu
VRAM/GTT sysfs and requires a live HIP/ROCr runtime-state stream for queue/copy
depth and quarantine; missing telemetry refuses the launch.

The live state producer is now present in
`runtime/gfx803_hip_rocr_telemetry.c`. The launch paths build and preload it.
It interposes `hipLaunchKernel`, `hipMemcpyAsync`, HIP stream/device
synchronization, and HSA queue create/destroy; publishes atomic state; checks
VRAM/GTT headroom before submissions; and refuses subsequent submissions after
quarantine or an envelope violation. Its counters are conservative API-boundary
accounting, not direct firmware-fence observation.

This remains a pre-dispatch contract. It is not yet an in-flight monitor and
does not itself constrain a process launched outside these repository paths.

### Baseline binding

`docs/receipts/gfx803_recovery_containment_regression_baseline_20261230.json`
binds the 01:41 llama-server recurrence and the 01:48 display/SDMA recurrence
to the two contracts as regression baselines.

## Verified

The CPU-only test run passed:

- C1b: 7/7;
- native HIP admission: 8/8;
- combined: 15/15.

No GPU, KFD, reset, tracefs, kernel module, or reboot was used.

## Exact remaining work

### P0 — kernel integration

Apply the C1b ordering to the exact deployed kernel path:

1. make the actual `kfd_resume` result observable and propagated;
2. unwind `kfd_locked` and partial queue-manager state on failure;
3. gate DRM scheduler restart behind successful KFD post-reset and health qualification;
4. compile/source-audit the selected CachyOS kernel against that change;
5. perform physical validation only on independently recoverable hardware.

The CPU contract is the acceptance oracle; it is not the deployed fix.

### P1 — native runtime integration

Complete the remaining deployment-boundary work:

1. expose the C1b quarantine state from the patched kernel path;
2. retain first-stall telemetry without waiting for bus loss;
3. add the actual `llama-server` launcher path if it is outside this checkout;
4. validate the interposer against the selected HIP/ROCr ABI on the target host.

The repository launchers now enforce the pre-dispatch gate and preload the
boundary producer. Direct binaries launched outside these paths remain outside
the integrated surface.

### P2 — closure receipts

After P0 and P1 integration:

- verify failed recovery becomes quarantine, not false reset success;
- verify an over-envelope workload is refused before dispatch;
- attach both historical receipts to the integrated test results;
- keep destructive live-reset testing off the sole display RX 580.

The current branch therefore has the contracts, tests, and baseline weld, but not
the deployed kernel fix or active native-runtime protection.
