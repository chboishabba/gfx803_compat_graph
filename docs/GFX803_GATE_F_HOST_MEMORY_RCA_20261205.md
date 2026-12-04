# December 4 Gate F / host-memory incident reconciliation

## Evidence and provenance

Receipt: [original preservation](receipts/gfx803_antigravity_display_reset_20261204.json), PR #7 head 6941b1be4c03ce77b6f65ce3f2ec6ce3acd3927e. Operator supplied journal excerpts and Gate F report on December 5; the full journals, core and dumps are not accessible through GitHub. Keep original receipt unchanged. The following times are the operator's December 4 local log times (+10:00 in the GPU receipt).

| Time | Observation | Scope |
|---|---|---|
| 15:39:49 | global_oom, Antigravity PID 963294 killed | kernel OOM |
| 15:55:13 | global_oom, Antigravity PID 1278705 killed | kernel OOM |
| 18:04:22 | systemd-oomd memory/swap threshold selection, Firefox unit 661 processes killed | host userspace pressure policy |
| 18:34:01.533803 | comp_1.1.0 timeout, PlasmaShell first named context | first logged GPU timeout; not first bad instruction |

At 18:04:22 oomd reports memory used 30295212032 / 33602850816 and swap used 33602662400 / 33602662400 bytes. Firefox swap usage 13.5G. Later operator snapshot has zram0 only, 31.3G logical swap, 18.2G used, 10GiB available RAM, root ZFS 95% full; PSI some/full avg10 0.68/0.63. Snapshot is NOT concurrent with first GPU timeout; no pre-stall PSI series or actual zram physical memory footprint. Do not infer pressure at 18:34 from the 18:04 measurement. Do not sum logical zram capacity as extra physical RAM. Separate host OOM process deaths from GPU reset; their interaction remains an open covariate. No swap or OOM policy changes performed.

## New cross-workload discriminator

Outer Gate F batch64/tile16/parallel2; source head reported 35009d50; 17/17 shaders compiled/validated, train/dev/heldout windows 4096/256/256 by 64. Operator reports steps 2–4 1272.1/1271.9/1209.6 target tok/s, maximum observed Vulkan submission 33.1ms, combined peak allocation 1.33GiB, failure during step5. These successful-step statistics do not bound the failed step, device-wide allocation, or HIP execution time.

Core independently identifies nested x369_geometric_p0 registered_update preflight adaptive_unified/ar, and main-thread float()/Tensor.item() -> hipMemcpyWithStream -> hsa_signal_wait_scacquire plus ROCr hardware exception handler. Exposure, not origin. Thus mixed HIP/Vulkan path; not a pure Vulkan negative control. KIQ -110, KCQ disable failure, suspend failure of candidate Python process, BACO, VRAM loss, later TC4 page-zero fault and repeating graphics timeouts reproduce earlier recovery geometry. Operator reports 84 C / 73 W AFTER reset with no Python/ROCm process running; pre-stall thermal sequence unknown. No proof of KFD/Vulkan contention, shader fault, SMU initiating fault, PASID reuse, or common cause. PlasmaShell first named affected context only.

## Exact application source audit (LeechTransformer 35009d50)

- [x369_geometric_p0.py](https://github.com/chboishabba/LeechTransformer/blob/35009d50/scripts/x369_geometric_p0.py#L410-L650), blob 5cf7f8095acb9322814ece55149f616d5dce812b: model.to(cuda:0), registered preflight runs actual training schedule without checkpoint publication; if SPV configured, ResidentAR created and resident_step called with model/problem. Per-step torch.cuda.synchronize, finite-parameter reduction and JSON print occur after resident step. A visible step receipt bounds completed steps, not precise failure point inside next.
- [x369_spv_learning.py](https://github.com/chboishabba/LeechTransformer/blob/35009d50/scripts/x369_spv_learning.py#L13-L145), blob 56b335e9ede17342a67cbf1cef46851d95f8c197: source_observe executes original torch model, packs route ids/signs with .cpu().numpy(); matches converts objective/CE to float. Lines 218–367 consumer_cut_step: source baseline, native baseline, source comparison, candidate modification, native candidate, reopened original source guard, scalar reporting. For odd t with resident_ar_consumer_cut_v2, head proposal path; conditional on actual registered backend kind (spec not available here). Both baseline and winning guard can expose scalar wait. Cannot identify exact failing float call from summary core.
- [x369_spv_model.py](https://github.com/chboishabba/LeechTransformer/blob/35009d50/models/x369_spv_model.py#L380-L490), blob 8bd3fce2e7375cb44ebb56d334c5fd0aea646ece: explicit CPU staging of token tensors, head credit numpy -> torch device, synchronization and coordinate word readback. Do not equate these with direct cross-API shared BO or external semaphore interop.
- [x369_gate_f_run.py](https://github.com/chboishabba/LeechTransformer/blob/35009d50/scripts/x369_gate_f_run.py), blob c1a959688f89796d8c404d9df46c56c4c1c41f50: registered preflight is part of admission; shader source gate is not sustained execution qualification.

The important overlap with March 30 WhisperX is the D2H completion exposure, not model type. Different kernels could produce the same downstream wait. The 33.1ms measured max is not an exclusion of a long in-flight command in the failed step. Treat shared kernel/firmware recovery failure as stronger evidence than shared initiating fault.

## P0 next cut (no launch)

1. Reuse existing host-progress and incident-join owners. Distinguish global OOM selection, oomd memory+swap selection, and actual kill lines; selections and kill lines are not independent death counts. Join only matching boot/monotonic intervals; host pressure preceding GPU fault remains unproved until sampled.
2. Offline ingest preserved raw journal and core backtrace on operator host, exact spec JSON and step receipts. Bind actual model source SHA and Vulkan ICD/HIP runtime/SMU/device identity. Decode all 13 dumps separately and verify per-file digest/size; receipt's single sha256_each value is not independent dump inventory. Determine original vs reset-aftereffects. Recover exact source stack frame if symbols allow.
3. For future ordinary workload observation (only after healthy independent recoverable hardware and current CPU acceptance), distinguish source baseline -> native baseline -> source scalar guard -> proposal -> native candidate -> source acceptance -> final finite check. Preserve existing source guards, no changes to optimizer or acceptance logic. Separate HIP-only, Vulkan-only and coupled paths with matched payload/identity before causal claims; do not replay Gate F, case4 or a destructive reset merely to obtain traces. Keep memory-pressure controls separate and avoid induced OOM.
4. Recovery endpoint remains complete hardware/queue/backing retirement, VM mapping and writeback evidence, then genuinely fresh workload acceptance. No kernel RFC deployment.

Existing parser extended with two specific selection markers and one regression fixture. Tests written, not run. No GPU, workstation or LILA engine changes. Original raw artifact bytes not rehashed.


## Cross-runtime offline first-divergence cut

Reuse the actual existing gemm_copy_chain 32x32 FP32 integer inputs and 2I multiplier, six stages GEMM/D2H/H2D twice. CPU struct-based little-endian FP32 oracle reconstructs each expected hash without Torch, NumPy or device. gfx803_cross_runtime.py audits existing HIP schema2 results, compares raw Vulkan/coupled exports 00-gemm.f32 ... 05-h2d.f32 (4096 bytes each), normalizes signed zero and stops at first divergence. This is a payload comparison, not route qualification; actual Vulkan/coupled exporters and matched boot/device/ICD/runtime/phase receipt are still outstanding. Existing VulkanGroundTruth only stores NPY metadata and must not be treated as correctness authority. Leech pinned source ResidentAR uses DASHICORE ResidentStream, but imports Torch and explicitly stages CPU arrays, hence not pure Vulkan. Reuse native owner for subsequent export rather than introducing another Vulkan engine. No GPU runner added or launched.

Host join now separates MemAvailable and logical swap gauges from allowlisted reclaim/fault/swap event deltas. scoped_host requires consecutive same-boot samples bracketing the entire specified window, an explicit maximum sampling gap and memory PSI/gauges; does not infer exact per-operation pressure or zram physical consumption. Eight CPU tests source-written, not executed. No historical raw logs supplied beyond original excerpt/receipt. Full current-tree acceptance pending.
