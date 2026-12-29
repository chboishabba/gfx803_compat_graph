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

### Native HIP/ROCr admission contract

`scripts/gfx803_native_hip_admission.py` consumes an observer snapshot and denies
pre-dispatch admission unless all of the following are qualified:

- gfx803 and HIP/ROCr runtime attestation;
- an identified telemetry source;
- reserved display headroom;
- VRAM and GTT headroom;
- pending dispatch and copy depth;
- no device quarantine.

Tests: `tests/test_gfx803_native_hip_admission.py`.

This is a pre-dispatch policy contract only. It is not yet an in-flight monitor,
does not itself constrain a running process, and has no effect until the native
launcher/runtime calls it.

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

Wire the admission and telemetry contracts to the actual native launch path:

1. obtain the observer snapshot from the selected HIP/ROCr process;
2. call admission before llama-server, Ollama, and PyTorch dispatch;
3. maintain bounded queue/copy accounting;
4. enforce display reservation and quarantine;
5. retain first-stall telemetry without waiting for bus loss.

Until this is wired, the script is a policy contract, not an active llama-server
guard.

### P2 — closure receipts

After P0 and P1 integration:

- verify failed recovery becomes quarantine, not false reset success;
- verify an over-envelope workload is refused before dispatch;
- attach both historical receipts to the integrated test results;
- keep destructive live-reset testing off the sole display RX 580.

The current branch therefore has the contracts, tests, and baseline weld, but not
the deployed kernel fix or active native-runtime protection.
