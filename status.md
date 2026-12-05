# gfx803 status — 14 November 2026

- **Overall:** reproducible Schaka ROCm 10.1 gfx803 candidate with measured
  native RX 580 functional GPU execution; **not accepted/released**.
- **Factory:** Phase A partially physically staged; Phase B accepted
  clean-client Cachix closure OPEN; Phase C full native Nix component
  build DAG OPEN; D lifecycle OPEN; E upstream contributions parallel.
- **Qualification:** ten-layer catalogue and evidence join exist.
  Original PyTorch OpInfo 1,583/1,774 passes with original skips,
  failures and fault candidates retained. Schaka FP16 suite 27/27
  passed; Triton four dtypes executed (numeric acceptance still
  separate); original direct MIOpen 23 entries: 18 pass, two
  inapplicable, historical pooling fault, activation OOM, groupnorm
  expected-boundary rejections conservatively classified failed.
- **Pooling:** individual 42/42 and shared-process prefixes 10/10 pass;
  historical original-binary VM fault remains unreproduced/cause open.
- **Reliability:** existing March 2026 WhisperX D2H/copy-wait
  → `ring gfx timeout` → reset/VRAM-loss investigation is a
  *cross-workload stability/queue assay* in RCA_TRACK_3, plus
  direct HIP/ROCr/HSA/KFD component qualification targets. Historic
  gfx7/8 KFD doorbell callback regression has independent
  kernel-build provenance gate. Do not conflate with MIOpen VM fault.
- **TopK:** source fix, 120-case focused semantic result and upstream
  PR #8 evidence exist; reviewed-wheel rebuild/paired large-input
  performance and upstream acceptance remain OPEN.
- **Next cuts:** original pooled binary A/B plus loader/KFD journals;
  direct HIP/ROCr/KFD tests; activation OOM and groupnorm negative
  controls; remaining OpInfo replay; scoped stability/release
  admission. No automatic promotion.

Full phase/deliverables reconciliation:
`docs/GFX803_PHASE_DELIVERABLES_RECONCILIATION_20261114.md`.

This is a dated evidence snapshot. Retained source-specific receipts
and original test logs take precedence over status prose.

- **14 Nov new critical regression:** pre-review patched TopK float32
  `[32,151936]`, k=50 hung GPU; KFD queue restore/resume then
  failed and the single display GPU wedged Plasma Wayland. Reboot
  required; stop running that cached wheel on this shape.
  Incident debugger max-cut:
  `docs/GFX803_TOPK_KFD_RESET_FORENSICS_20261114.md`.


## Active parallel source investigation — 14 November

- **K1/K2 operator:** matching incident-boot CachyOS GFX8
  amdgpu/KFD module, symbols, callback/queue source, then first
  KIQ `-110`, KCQ disable and KFD quiesce/restore/resume error.
  OPEN; no presumed successful source/binary match.
- **T1 integration:** old cached-wheel TopK dispatch, HSACO,
  shape/grid/resource and first-failure attribution. OPEN.
- **J1 evidence join:** compare independent T1/T2 call traces
  against immutable raw incident journal/CSV; OPEN.
- **Safety:** no known-wedging TopK rerun on the only
  display GPU; no release promotion from partial reset success.
- **Handoff and phases:**
  `docs/GFX803_TOPK_KFD_PARALLEL_WORKBOARD_20261114.md`.


## K1/K2 handoff received — 14 November (`07a52c7`)

- Kernel/module SHA + Build ID recorded; gfx8 SDMA doorbell callback
  found in running module, registered in upstream v7.3 reference for
  Polaris. First retained KFD failure is `Failed to quiesce KFD`;
  subsequent queue restore/resume, KIQ `-110`, KCQ errors retained.
- Exact CachyOS source package / DWARF **OPEN**; callback invocation
  during incident **UNKNOWN**; exact first internal KFD failing branch
  **OPEN**, as is original TopK kernel attribution. No GPU rerun.
- Handoff: `docs/receipts/gfx803_kfd_kernel_source_handoff_20261114.json`.
  Next cut: `docs/GFX803_TOPK_KFD_PARALLEL_WORKBOARD_20261114.md`.


## K2.03 source branch mapped — `43e70ef`

- Upstream-reference `amdgpu_amdkfd_gpuvm.c:2535` →
  `kgd2kfd_quiesce_mm` → `kfd_process_evict_queues` →
  `dqm->ops.evict_process_queues` → qualifying nonzero return
  → first logged `Failed to quiesce KFD`. Static call mapping
  complete; **incident-time return value OPEN**.
- **K2.04:** select real Polaris DQM eviction function and enumerate
  source-level failure/error returns. **K2.05:** dynamically confirm
  actual first failed operation if evidence becomes available.
- Later KIQ `-110`/KCQ errors must not be mislabelled the
  quiescence return. Exact CachyOS source match and first TopK
  kernel still OPEN. No GPU rerun or kernel patch.


## K2.04 mapped — `635b40c`

- Post-reboot Polaris `80003` with `sched_policy=0`, `uni_mes=1`
  selects `evict_process_queues_cpsch` → `remove_queue_mes` →
  `adev->mes.funcs->remove_hw_queue` in the v7.3 reference source. Its
  failure escalation can reach `reset_queues_mes` and `kfd_hws_hang`.
- **K2.04 is conditional, not incident-selected:** the retained
  unsuccessful-preemption diagnostic is emitted only by the non-MES branch in
  that reference source. Resolve incident-time MES state/source divergence
  before treating `remove_hw_queue` as causal. No callback invocation or
  incident return value was observed.
- No GPU rerun or speculative patch. TopK kernel T1,
  exact CachyOS source package, and KFD causal join J1 OPEN.


## K2.05/T1 offline tooling — 14 November

- Five implemented source tools (incident SHA/event audit, tracefs
  inventory/explicit scoped tracing, original TopK wheel resource
  inventory, exact hashed module disassembly, evidence join) and
  focused CPU-only tests are committed. **Host execution pending**.
- Runbook: docs/GFX803_K205_T1_IMPLEMENTATION_RUNBOOK_20261114.md.
- K2.04 MES/non-MES contradiction remains; K2.05 actual incident
  branch/return OPEN, T1 actual TopK GPU kernel OPEN, release BLOCKED.
- No GPU jobs or new kernel patch were performed by this sprint.


## Offline evidence acceptance — `39471ee`

- Operator executed K2.05/T1 offline suite **12/12 PASS**;
  incident SHA and exact postboot AMDGPU module SHA/Build ID verified.
- Both MES and non-MES eviction branches compiled; actual incident
  branch and return unknown. Original TopK `libtorch_hip.so`
  SHA prefix `dd0b4030` recorded; **selected HSACO unknown**.
- Host receipts: `/mnt/truenas/comet-net/experiments/gfx803_k205_t1_static_20261114/`
  (not presumed uploaded). No GPU/HIP execution.

## K2.06/T1.04 source-and-binary attribution — 14 November

- **Correction:** `uni_mes=1` does not by itself select the KFD MES path on
  Polaris. In the v7.3 reference, KFD receives `adev->enable_mes`; that field
  is set only for GC11/GC12 MES IP blocks, not GFX8. The reference Polaris
  route is therefore non-MES `execute_queues_cpsch` →
  `unmap_queues_cpsch`, consistent with the preserved preemption-timeout log.
- This replaces the prior conditional MES/remove-queue hypothesis as a
  reference-source explanation. Exact CachyOS source equivalence and the
  incident-time internal errno remain OPEN.
- The retained pre-review TopK source routes both large vocabulary cases to
  **mbtopk**, not warptopk or sbtopk. `libtorch_hip.so` build ID
  `392fee76f7a23e82b345dae1b40d02bd0ea32cd5` and SHA-256
  `dd0b4030…` are recorded, but selected HSACO/kernel remains OPEN.
- Evidence: `docs/receipts/gfx803_k205_t104_source_binary_attribution_20261114.json`.
- K2.05/T1 and stable KFD reset recovery **OPEN**; prioritize
  historical boot state and offline TopK code-object mapping,
  then only a recoverable non-display-host trace.


## T1.05 offline ELF/code-object tooling — 14 November

- Exact candidate HIP SHA/Build ID gate, TopK ELF symbol/fatbin
  inventory, optional AMDGPU ELF candidate extraction, regression
  tests and extended KFD/TopK join committed, **host run pending**.
- K2.06 GFX8 non-MES reference path, T1.04 mbtopk source candidate
  established by 7e0d5dd; T1.06 source→binary build linkage and
  T1.07 actually selected kernel/HSACO **OPEN**. K2.05 actual KFD
  return and KFD durable recovery remain OPEN.
- Runbook: docs/GFX803_T105_K206_MBTopK_BINARY_MAXCUT_20261114.md.
- No new GPU runs, kernel fixes or Schaka PR changes.

## T1.05 host audit executed — 14 November

- CPU-only audit completed after its output guard was corrected: 25/25
  focused offline tests passed.  The guard now streams TopK-matching symbol
  lines from the large ELF and records the complete matching count separately
  from the 300-entry display cap; ordinary `.rodata` is no longer mislabeled
  as an offload payload.
- The exact candidate `libtorch_hip.so` identity was reconfirmed: SHA-256
  `dd0b4030c4034fdab10daa48dd260397f4de2348ad1cec7ef95474ebd05fa0d2`,
  Build ID `392fee76f7a23e82b345dae1b40d02bd0ea32cd5`.  It has one
  `.hip_fatbin` payload (42,919,798 bytes; SHA-256
  `35733398518e0a82aadbf64a7f9e80874069f4da40e401b4bf772cab37623de3`).
- The bounded scanner found no directly embedded AMDGPU ELF in that payload.
  This is **inconclusive**, consistent with a wrapped or compressed code-object
  format; it does not eliminate `mbtopk`, identify a gfx803 HSACO, or identify
  the incident dispatch.
- Host-local superseding receipt directory:
  `/mnt/truenas/comet-net/experiments/gfx803_t105_k206_20261114_r2/`.
  The first directory is retained as a superseded tool-output attempt, not
  evidence.  No HIP initialization, GPU workload, trace attachment or kernel
  modification occurred.


## T1.08 fatbin container investigation — `052889b` handoff

- Operator: 25/25 offline tests PASS; exact `libtorch_hip.so`
  SHA/Build ID reconfirmed, 42.9 MB HIP fatbin extracted,
  6,045 TopK-matching host symbols, no directly embedded
  AMDGPU ELF found (inconclusive).
- Added `gfx803_mbtopk_offload_container_audit.py`:
  offline CCOB/Clang header parser, SHA, optional
  `clang-offload-bundler --list`, exact advertised gfx803
  target extraction with fail-closed bounds.
- CPU-only tests: `test_gfx803_mbtopk_offload_container.py`.
  **Committed; host execution pending**.
- See `docs/GFX803_T105_K206_MBTopK_BINARY_MAXCUT_20261114.md`
  for one-run commands and the preferred small JSON data handoff.
- K2.05 incident fence return and T1.07 actual executing HSACO
  remain OPEN; no GPU run.

## T1.08 CCOB/container audit executed — 14 November

- The fatbin is a CCOB v3 compressed container.  Its first header describes
  an internal member, not the full concatenated payload; the declared-size
  mismatch is therefore not classified as corruption.
- The matching staged ROCm 10.1 `clang-offload-bundler` lists one unique
  target, `hip-amdgcn-amd-amdhsa--gfx803`, repeated **219** times alongside
  219 host bundles.  The target parser was corrected to accept the normal
  `hip-` spelling and record unique IDs plus occurrence counts.
- Offline unbundling of that explicit target produced a 5,246,152-byte
  AMDGPU ELF with `gfx803` flags (SHA-256
  `3aacb81a0c571c10d842922935db1f248a59602746d0497f5aa383fad101a0c8`).
  It remains local; neither it nor the 42.9 MB fatbin is committed.
- Static symbols and metadata contain no readable `mbtopk`, `topk`, or
  `gather` label.  That does not refute the source candidate and is not proof
  of incident dispatch; T1.07 remains OPEN.  No GPU/HIP work occurred.


## Integrated T1.09–T1.12 / K2.07–K2.08 host run prepared

- a45ad49 original gfx803 HSACO receipt remains accepted:
  5,246,152-byte extracted object, SHA 3aacb81a0c57…,
  one gfx803 bundle class present 219 times, no named mbtopk
  symbol in initial scan. Historical execution still unproven.
- Implemented: exact SHA and machine-gated ELF metadata,
  bounded AMDGPU MessagePack PT_NOTE kernel fields,
  original TensorTopK source hash/launch terms, optional
  metadata-scoped ISA disassembly, targeted non-MES source audit,
  inert dedicated-host KFD trace proposal, full fail-closed join.
- Single CPU-only runner:
  scripts/run_gfx803_t109_k207_offline.sh.
  Runbook: docs/GFX803_T109_K207_FULL_OFFLINE_HANDOFF_20261114.md.
- **New host tests have NOT yet run.** No GPU, tracefs or
  kernel operation; no release, patch or causal admission.
- T1.06 original binary/loader linkage, T1.07 actual
  incident kernel, K2.05 internal KFD error, K2.07 exact
  CachyOS match, and stable recovery remain OPEN.


## T1.13–T1.14 full CCOB membership audit implementation

- **11223f6:** operator accepted 61/61 CPU-only contracts and
  committed four HSACO/source/evidence-join receipts.
- Pure Python AMDGPU note decoder: 336 kernels in prior 5.25 MB
  gfx803 object; zero *readable* TopK-name matches (not a
  negative result against mbtopk).
- New SHA-verified, header-length-bounded CCOB member index and
  offline per-member gfx803 unbundle/metadata/TopK-name
  inventory implemented. Unit tests committed but **not yet
  host-run**.
- Runbook:
  docs/GFX803_T113_T114_CCOB_ALL_MEMBERS_20261114.md.
- T1.06 original build/loader proof, T1.07 actual incident
  dispatch, K2.05 internal fence return and release all OPEN.

## K1.03/K2.01 exact CachyOS source and callback audit — 14 November

- The published `cachyos-7.3.0-2.tar.gz` source release was retrieved to
  TrueNAS and SHA-256 verified as
  `cb70a96c13f491230366596d72698f5192f907e6c457ef25b03d28eacc99a23a`.
  Only the relevant AMDGPU/KFD files were extracted.
- Four central KFD source files and `kfd_queue.c` are byte-identical to the
  Linux v7.3 reference used by the earlier static analysis. The exact
  CachyOS release source therefore confirms the non-MES
  `unmap_queues_cpsch -> amdkfd_fence_wait_timeout` log site, the KIQ ring
  test helper, and the KCQ-disable error site.
- The 2025 gfx7/8 doorbell fix is **present**, not missing: both gfx7 and
  gfx8 bridge tables register intentional zero-return
  `kgd_hqd_sdma_get_doorbell` stubs. Read-only postboot-module disassembly
  found both compiled stubs returning zero. The distinct gfx7/8 AQL
  half-queue-size validation is also present.
- These facts do not establish historical callback invocation, the incident
  fence return, or a source-to-rebuilt-module identity. The TopK dispatch and
  KFD recovery remain separate causal gates. Receipt:
  `docs/receipts/gfx803_kfd_exact_release_doorbell_queue_20261114.json`.

## Cross-incident reset-order audit executed — 14 November

- The cross-incident RCA is accepted as a **shared recovery-failure class**,
  not a claim that Ollama, WhisperX, Wayland and TopK share one initiating
  kernel bug. The first retained November timeout is a KWin gfx timeout; the
  historic TopK process remains a temporal trigger rather than proven first
  non-progressing kernel.
- Six CPU-only audit contracts passed against the SHA-verified CachyOS
  `7.3.0-2` extraction. Its source retains: reset-lock-before-KFD-preempt in
  normal and PCI recovery, scheduler-resume-before-GPU/KFD-post-reset, and no
  restore-during-reset `-EAGAIN` guard. The GFX8 KIQ quantum exemption is
  already present.
- The later 12:40:55 `qcm fence wait loop timeout expired` message maps to
  the exact source branch returning `-ETIME`; it does **not** supply the
  unknown internal return for the first 12:39:28 quiesce failure.
- Receipt: `docs/receipts/gfx803_gfx8_reset_order_audit_20261114.json`.
  No GPU/HIP execution, module replacement, dynamic trace or recovery claim
  occurred. A causal patch still requires a non-display, independently
  recoverable host.

## 14 November — persistent Polaris GPU wedge: recovery critical path

- **Problem definition:** RX580 GFX8 becomes unusable after a workload-triggered ring/queue stall. The host's emergency terminal remains usable; manual driver reset and Wayland restart have not restored GPU function. In November, first KFD queue-preemption failure and KIQ `-110` preceded BACO, which was followed by repeated resets (up to reported reset 62), VRAM loss, and no durable accelerated desktop.
- **R0 evidence:** historical March and November traces + source error paths established; initiating instruction or universal single culprit **not proven**.
- **R1 hardware reset:** OPEN and **highest priority** — source-trace GFX8 CP/MEC, KIQ/KCQ, soft-reset, BACO, GPUVM/GART and firmware reinitialization; determine earliest failed *post-reset* fence.
- **R2 upstream applicability:** PARTIAL — v6.13/6.19/7.3 reset ordering and verified 7.3.0-2 source, existing GFX8 KIQ quantum exemption and fixed doorbell callbacks. NAK'd reset-lock reorder is not a deployable fix. Earlier Arch-era exact kernel metadata may still be missing.
- **R3 recovery integrity:** DRAFT in [PR #7](https://github.com/chboishabba/gfx803_compat_graph/pull/7). Reset-aware `start_cpsch` RFC, CPU-only C model and patch context tests. `kgd2kfd_post_reset` failure may be ignored by AMDGPU caller and leave KFD locked; **none of this proves physical GPU recovery**.
- **R4 actual hardware correction:** OPEN; not written, not kernel-built or reviewed. Avoid installing R3 RFC on the display GPU.
- **R5 physical validation:** BLOCKED without an independent recoverable gfx803 host. Acceptance requires fresh KIQ/KCQ/GFX/SDMA progress, fresh `/dev/kfd` and KFD dispatch, and new accelerated DRM/Wayland rendering **without reboot**.
- **R6 stable factory release/upstream:** BLOCKED until R4/R5; historical 120-case TopK and bounded C2 passes are scoped trigger/semantic controls, not recovery acceptance.
- **Current source of truth:** [docs/GFX803_PHASE_DELIVERABLES_RECONCILIATION_20261114.md](docs/GFX803_PHASE_DELIVERABLES_RECONCILIATION_20261114.md), section *GFX8 persistent GPU wedge: authoritative recovery roadmap (R0–R6)*. Track work under the existing draft PR #7.

## R1/A1–A2 source-traced post-BACO failure — 14 November

- **New source audit:** [docs/GFX803_R1_SOFTRESET_BACO_POSTRESET_VM_RCA_20261114.md](docs/GFX803_R1_SOFTRESET_BACO_POSTRESET_VM_RCA_20261114.md). `gfx_v8_0_hw_fini` ignores `gfx_v8_0_kcq_disable` failure; first `KIQ -110` before BACO does not establish post-BACO KIQ nonprogress. Normal full-resume phase2 includes gfx/KIQ/compute scratch ring tests; `GPU reset(2) succeeded!` suggests they may have completed **transiently**, not that KWin's subsequent VMID7 graphics memory access was valid.
- **Original measured counts:** [docs/receipts/gfx803_r1_nov14_reset_recovery_counts_20261114.json](docs/receipts/gfx803_r1_nov14_reset_recovery_counts_20261114.json): 1,308 lines, 88 soft-reset starts and 88 reported soft-reset successes; two full-reset-success log entries, counters 2 and 62. Both have a fresh gfx timeout 2 seconds later. First post-BACO VM fault is KWin VMID7/PASID7 from TC3.
- **GART-vs-user-VM distinction:** `gmc_v8_0_gart_enable` establishes MC/GART setup and VMID0 flush, **not** KWin VMID7 post-VRAM-loss BO/page-table restoration. Normal KWin CS updates PDEs/BOs separately.
- **New CPU-only tooling:** `scripts/gfx803_reset_wave_chronology.py` with `tests/test_gfx803_reset_wave_chronology.py`; host/CI execution not yet asserted. No GPU, kernel patch, driver reset or graphics execution in this step.
- **Gate result:** R1 source state machine substantially mapped; actual H1 residual CP versus H2 graphics GPUVM stale mapping versus H3 firmware/ASIC under load **OPEN**. Next A2a trace post-reset BO/VMID/context revalidation, then design specific R4 correction. Keep PR #7 as existing recovery rollup.


## 14 November — T1/T2 initiating-failure cut (pre-timeout corruption + reviewed SVM race)

- **T1 incident join source-complete, physical initiating dispatch OPEN:** March 20 Ollama pink/green checkerboard then first cited `comp_1.3.1` timeout; March 25 and Nov 14 first recorded gfx/KWin timeouts; WhisperX long-file transcribe/align failures vary and profiling changes outcomes. User has confirmed visible corruption immediately before GPU crash. This does **not** identify the first device instruction.
- **T2 ordinary TTM/graphics VM sync source-mapped:** BO move DMA fence, TTM cleanup, KFD/BO reservation synchronization, VM PT/PDE updates and CS job dependencies exist in v7.3; do not assert an absent fence without a specific broken producer→consumer edge.
- **T2 SVM high-alpha:** Linux v7.3 `kfd_svm.c::svm_range_evict` lets a second XNACK-off MMU invalidator return before the first `kgd2kfd_quiesce_mm` finishes. AMD independently proposed a process `evict_lock` on Nov 9, Reviewed-by Felix Kuehling. **Source race established, incident association unknown.**
- **RFC backport staged:** [v7.3 SVM patch](patches/linux/gfx803-t1-svm-concurrent-eviction-v73-rfc.patch), direct original-source four-hunk check completed, CPU-only interleaving and git-apply tests committed. Executed [35/25-state ordering receipt](docs/receipts/gfx803_t2_svm_two_notifier_exhaustive_model_20261114.json) confirms original unsafe early return and successful-quiesce mutex negative control. Kernel compile and full committed Python test run **not** verified.
- **Evidence and gates:** [T1/T2 source and falsification matrix](docs/GFX803_T1_T2_PREHANG_MAXCUT_SOURCE_AND_SVM_RACE_20261114.md). Before declaring the SVM patch to fix RX580: prove an actual SVM mapping, overlapping MMU invalidations and queue-preemption interval in the failing workload. DPM/VRAM physical instability and actual first TopK dispatch remain open.
- **External-control correction:** July SDMA multi-GPU drain and Sept gfx12 DCC workarounds are not direct single-GFX8 fixes; #4919 is RX6800 XT, #6386 gfx1103, CachyOS #930 RX590 PRT, Bazzite #3383 genuine RX580 artifact report. `reset_method=1` is **mode0**, not legacy.
- All patches remain **draft under PR #7**; no module loaded, no deliberate known-hang workload on single display RX580.

## 14 November — 60-reference ledger and source-specific userptr correction

- [External/source ledger](docs/GFX803_EXTERNAL_REFERENCE_LEDGER_20261114.md) now retains **60 original reference records**, covering source, reports, technical controls, earlier recovery threads, misleading hardware matches, inaccessible archives and negative controls. Source-truth is never inferred from a matching issue number across repositories or a matching numeric archive suffix across hosts.
- [T1/T2 RCA](docs/GFX803_T1_T2_PREHANG_MAXCUT_SOURCE_AND_SVM_RACE_20261114.md) distinguishes March Ollama's verified `amdgpu_amdkfd_gpuvm.c::init_user_pages` **userptr** error from the separate KFD SVM concurrent-eviction bug; `MMU_NOTIFY_UNMAP` is not the same branch as `svm_range_evict`.
- AMD's reviewed Nov 9 SVM fix gives pageable `hipMemcpy` >1 MiB as a candidate SVM registration route; do not assume **all** hipMalloc workloads use SVM, nor that **none** do. Concrete failing-process SVM/notifier overlap remains OPEN.
- July/September original `lists.freedesktop.org` messages were inaccessible, not disproven by unrelated messages with same ID on other archive sites. gfx12 DCC and multi-GPU SDMA source leads remain **non-GFX8 direct patches**.
- No host trace, kernel build or physical ROCm stress run was performed for this documentation audit.


## 14 November — major offline T1/T2 implementation and gate receipt

- **New canonical deliverables:** [T1 original dispatch/memory provenance](docs/GFX803_T1_DISPATCH_MEMORY_PROVENANCE.md), [T2 B1–B4 KFD/SVM/userptr/fence audit](docs/GFX803_T2_KFD_SVM_USERPTR_FENCE_AUDIT.md), and [8-input evidence gate receipt](docs/receipts/gfx803_t1_t2_gate_matrix.json). Retained original TopK 1,308-line journal, unpatched-safe benchmark, November incident notes, March Ollama/WhisperX notes and old source/binary receipts inspected via repository connector.
- **Executable offline tooling:** `scripts/gfx803_incident_join.py` plus `tests/test_gfx803_incident_join.py`; `scripts/gfx803_kfd_event_correlation.py` plus `tests/test_gfx803_kfd_event_correlation.py`. No kernel symbols probed, no trace enabled, no GPU executed. **Python test suite not yet verified in current run**; source-level evidence join receipt is executed and committed.
- **T1 accepted facts:** March Ollama recorded `comp_1.3.1` and userptr `init_user_pages -1`; March WhisperX D2H/H2D host wait and profiler effect; November first recorded gfx `kwin_wayland`, pre-hang visual corruption confirmed, source-selected TopK `mbtopk` but original HSACO/dispatch unknown. No original Nov devcoredump bytes after reboot.
- **T2 exact statuses:** B1 XNACK-off SVM two-notifier source race/model + RFC present, actual incident activation OPEN. B2 March userptr source call known, error cause OPEN. B3 first original KFD fence return/queue OPEN, late -ETIME distinct. B4 normal TTM/PTE/GFX sync edges source present, specific broken edge unproven.
- **New witness acceptance:** two distinct *registered* SVM ranges, matching capture/boot/mm/PASID, non-UNMAP XNACK-off invalidations, second returns before first KFD quiesce finishes; cross-boot/PASID/UNMAP/missing-registration controls fail closed. Such a witness still would not alone prove an RX580 hang cause.
- [61-record source ledger](docs/GFX803_EXTERNAL_REFERENCE_LEDGER_20261114.md) remains authoritative; retain misleading GPU-generation references as explicit negative controls.
- **R4/R5:** SVM fix remains a source-context RFC not kernel-built or physically accepted; complete no-reboot GPU recovery remains OPEN. Continue in existing draft PR #7 only.


## 14 Nov — original-core-pinned destructive one-shot handoff staged

- **New operator-only reproduction kit in draft PR #7:** [case4 runbook](docs/GFX803_CASE4_ONE_SHOT_TRIGGER_CAPTURE_RUNBOOK_20261114.md), `scripts/gfx803_one_shot_repro_capture.py` (dry-run default/interactive manual arming, kernel journal and child output fsync, heartbeat), `scripts/gfx803_one_shot_case4.py` (original `_one(4,10,50)` from existing benchmark, runtime binary hash pin), `scripts/gfx803_case4_kfd_returns.bt` (inert until separate authorized bpftrace command), `scripts/gfx803_durable_stream.py` (line fsync), `tests/test_gfx803_one_shot_capture.py` (10 CPU-only contracts).
- Source evidence from [incident-time recovered Python core](docs/receipts/gfx803_topk_incident_core_provenance_20261114.json) distinguishes original `libtorch_hip` SHA `c1ad552aac76766b14ad78b993b5e3ee7a3b72c7fc48b7d72345516cf6fba7ff` and Build ID `3d27b29d191725660bbc4b8a83cb2f4753a09921` from prior offline source-candidate ELF `dd0b403...`. Do not conflate either.
- **No run performed** and the new harness unit tests have **not been executed** in this tool session; operator-reported previous 38/38 suite pass covers earlier state only. User will decide when/if to arm on their display GPU.
- **Risk:** case4 historically hangs the shared gfx/compute device and makes Wayland unusable until reboot. The wrapper never auto-reboots, auto-resets, attempts a GPU post-fault healthcheck or repeats. ROCprof may change timing and lose buffered traces on SIGABRT; KFD return probes can be missing or alter timing. Preserve both limits.
- Remains OPEN: actual new-run first stalled GPU kernel/HSACO and KFD first return, SVM/userptr active-range status, physical kernel fix and recovery without reboot.


## 14 Nov — one-shot capture and postboot evidence join staged for operator

- New [one-shot trigger/dual-channel capture runbook](docs/GFX803_CASE4_ONE_SHOT_TRIGGER_CAPTURE_RUNBOOK_20261114.md) with exact incident Nix overlay, libtorch hash, single case4 `_one(4,10,50)`, manually armed KFD return bpftrace, optional ROCprof kernel/HSA/HIP/memory tracing, line-fsynced host journaling and child receipt, and bounded tail after abort.
- `scripts/gfx803_one_shot_postmortem.py` and 7 CPU-only synthetic tests now join new-run first KFD returns, kernel journal and ROCprof output **without** claiming that any submitted kernel was first stalled or that a missing profiler tail proves no launch.
- `scripts/gfx803_one_shot_repro_capture.py` requires local TTY typed risk acceptance, dry-run default, no GPU in parent; baseline arm rejects missing active KFD return probe; kernel probe startup/trace verification is mandatory when specified. 1 GiB default core cap, 20s post-abort journal tail, host heartbeat, no automatic reset/retry/reboot. Optional `--mode rocprof` can alter timing and buffers may not flush on abort.
- **12 new launcher tests + 7 postmortem tests not executed in this tool session**; prior 38/38 PASS was operator-reported before the new files. Source audited, staged in same draft PR #7.
- External original source ledger now **61 source records**, including ROCprofiler-SDK official tracing docs. **The user will decide whether to risk their sole display RX580; no actual attempt occurred here.**


## 14 November — manually armed case-4 triggerer and post-reboot collector

- Original Nov Python core recovered in `d821899`: **incident** `libtorch_hip.so` SHA `c1ad552aac76766b14ad78b993b5e3ee7a3b72c7fc48b7d72345516cf6fba7ff` / Build ID `3d27b29d191725660bbc4b8a83cb2f4753a09921`; original Nix torch-site and staged ROCm 10.1 verified, SGEMM shim preloaded. Earlier static candidate `dd0b...` is **not** the incident-loaded ELF. GPU HSACO and original first KFD internal return remain unknown.
- [Operator morning runbook](docs/GFX803_CASE4_ONE_SHOT_TRIGGER_CAPTURE_RUNBOOK_20261114.md), [one-shot default-preflight launcher](scripts/gfx803_one_shot_repro_capture.py), [opt-in KFD return probes](scripts/gfx803_case4_kfd_returns.bt), [boot-ID postmortem collector](scripts/gfx803_one_shot_postmortem.py) and two CPU-only test suites committed in same PR #7.
- Real case 4 `_one(4,10,50)` runs **only** with interactive `--arm` and a matching typed local TTY acknowledgment, and only after immutable core SHA/Build ID verification; kernel journal and loaded maps captured with per-line fsync, optionally KFD kretprobes and pinned ROCprof kernel trace. No automatic repeat, reset, healthcheck or reboot; original benchmark default safehost protection untouched.

## 29 Nov — one instrumented case-4 observation preserved

- The manually authorized ROCprofv3 + KFD-return-probe run completed once against the exact incident `libtorch_hip.so` SHA/Build ID: correct values and indices, 5.4599 ms median, process return code 0. The compact hash-bound receipt is [`gfx803_case4_rocprof_instrumented_20261129.json`](docs/receipts/gfx803_case4_rocprof_instrumented_20261129.json); raw artifacts remain on TrueNAS.
- The 1,283-record kernel trace contains the sort-backed ROCprim route (549 `radix_sort_onesweep`, 61 postprocess and 61 index/segment records), not `mbtopk`, `sbtopk`, `warpMergeSortTopK` or `gatherTopK`. ROCprof explicitly replaced the device-memory queue with a system-memory intercept queue, so this cannot identify the uninstrumented 14 Nov first stalled kernel.
- All 25 observed KFD `fence_wait`, `unmap`, and `quiesce` returns were zero; `kernel-follow.log` was empty and no SVM-range/PASID events were captured. Historical first-failure return, actual historical HSACO and durable reset recovery remain **OPEN**. Do not repeat the display-GPU repro absent improved capture or independently recoverable hardware.
- **Physical gates remain OPEN:** first actual historical GPU kernel, queue/PASID/fence, original KFD return, SVM/userptr overlap and durable post-reset graphics. The one instrumented run above did not reproduce a fault; it is not a general stability result. The capture might wedge the only GPU; no repeat is authorized absent improved capture or independently recoverable hardware.

## 29 Nov — exact unprofiled baseline also completed once

- A second manually authorized run used the same exact incident `libtorch_hip.so` SHA/Build ID and case-4 parameters **without ROCprof**. It returned `0`, produced correct values/indices, and measured 5.3415 ms median. Receipt: [`gfx803_case4_baseline_observation_20261129.json`](docs/receipts/gfx803_case4_baseline_observation_20261129.json).
- The KFD probe recorded 15 successful returns (six fence waits, six unmaps, three quiesces; all `0`). This falsifies the narrow theory that the normal device-memory queue alone deterministically causes the fault. It does **not** make the historical hang disappear: device state, timing, allocation history, dispatch selection and the unrecorded original environment remain candidate conditions.
- No ROCprof trace was collected in this baseline by design, and both the journal follower and child stdout files were empty. Thus it adds repeatability evidence, not historical kernel attribution. No further display-GPU repetition is authorized by this observation.

## 29 Nov — incident ELF audit executed without GPU work

- The incident-bound offline audit completed its 6/6 CPU-only tests and verified the exact `c1ad552a…` / `3d27b29d…` ELF identity. Its compact receipt is [`gfx803_incident_elf_offline_host_20261129.json`](docs/receipts/gfx803_incident_elf_offline_host_20261129.json); the large member-level reports remain on TrueNAS.
- All 219 CCOB members were indexed: 211 decoded AMDGPU metadata, eight remain metadata-unknown, and ten decoded members contain the sort-family name matches. This is code inclusion only. Registration-call linkage, historical selected HSACO and historical first stalled instruction remain **OPEN**.
- The successful baseline and ROCprof observations have matching pinned binary/runtime inputs but explicitly different capture modes. The baseline success therefore rules out neither a stateful fault nor an algorithm/dispatch-sensitive fault.

## 29 Nov — case 4 frozen; exact incident ELF offline attribution

Paired successful receipts reconciled with original core in [T1 A2.2](docs/GFX803_T1_DISPATCH_MEMORY_PROVENANCE.md). Earlier dd0b4030 static inventories are not the c1ad552a incident binary. Next: existing artifact comparison and exact incident ROCprim source/registration linkage, offline only. No further case-4 runs authorized. Historical dispatch, state-dependent trigger and durable recovery remain open.

## 29 November — authoritative recovery next cut

See [unified recovery roadmap](docs/GFX803_UNIFIED_RECOVERY_ROADMAP_20261129.md). Case 4 frozen, offline only. Cross-incident matrix and reset-generation admission model source written; tests pending. Exact incident ELF 219 indexed/211 decoded/8 unknown; 10 sort-family members; historical dispatch and recovery remain open. This supersedes earlier plans to repeat case 4; numerical and operator qualification remain separate.


## 30 November — reconciled trigger/recovery dependency

See the [unified roadmap](docs/GFX803_UNIFIED_RECOVERY_ROADMAP_20261129.md) and [phase/deliverables ledger](docs/GFX803_PHASE_DELIVERABLES_RECONCILIATION_20261114.md). Source correction, deterministic CPU fault injection and exact-target kernel build do not require reliable reproduction of the original crash. Original-trigger causal attribution is parallel P0, offline-only on this host; representative actual fault and fresh post-reset compute/graphics are required for physical acceptance on independent recoverable hardware. Original case4 remains frozen. Existing models are source-written, integrated kernel correction and verification pending. Three isolated RFCs are not production-ready. This section supersedes prior arming/replay guidance.


## 30 November — P0-H host-progress lane

See [host progress, scheduling and completion attribution](docs/GFX803_HOST_PROGRESS_P0_20261130.md). Host CPU saturation, per-thread starvation, CPU preemption latency, kernel lock waits, IRQ/workqueue completion, memory reclaim and I/O/NFS pressure are not comprehensively excluded. Emergency TTY usability bounds persistent total host lockup only; GPU queue preemption failure is not CPU preemption evidence. H0–H7 deliverables and falsifiers are authoritative in the linked working document. Reuse existing CPU hotspot, WhisperX pressure-control and durable heartbeat infrastructure. Extend causal state with CPU progress C, lock dependencies L and interrupt/completion progress I. Parallel P0 lane, not a prerequisite for independent kernel error-handling fixes. No reliable original crash reproduction prerequisite for implementation; case4 frozen. Raw telemetry not reopened; no tests or new capture executed.


## P0-H passive collector initial implementation

Added scripts/gfx803_host_progress.py and gfx803_host_progress_join.py plus seven CPU-only tests. Bounded procfs sampling of CPU/PSI/VM/IRQ/softirq and explicit TIDs, boot and clock anchors, bounded separate writer queue and drop counts. Offline join computes counter deltas only across contiguous same-boot samples, rejects counter resets and TID reuse, reuses incident digest. No causal verdict from counters. Writer drain/fsync can still block on I/O; use local storage, not NFS. H0 raw artifacts, PSI/IRQ delta decoding, scoped dependency events and clock alignment, H6 richer synthetic controls, overhead validation and all execution remain outstanding. No GPU or trace access. No host handoff yet. Kernel correction lane unchanged.


## P0-H counter and scoped event join

Extended existing collector with bracketed realtime/monotonic anchor; extended join with PSI cumulative microsecond deltas, vmstat deltas and IRQ/softirq per-CPU count deltas keyed by IRQ label and CPU identity. Added offline supplied-event discrimination for worker dependency, lock wait, device writeback/host completion and device nonprogress with verified host service; requires matching boot/device/dependency and explicitly monotonic intervals. Overlapping intervals are not directional causal proof; nonoverlap remains ambiguous. Clock conversion from raw historical logs and authenticated source event adapters remain open. Thirteen new regression tests written, not executed. Collector persistence may still block; no host handoff. Case4 frozen, no GPU access or trace activation.


## P0-H historical adapters and passive runner

Added gfx803_host_progress_history.py, eight regression cases and run_gfx803_host_progress.sh. Journal JSON export preserves boot and receive timestamp separately from unknown actual occurrence; heartbeat requires original preflight boot identity. Conditional bracketed wall alignment rejects inconsistent offsets, cross-boot and extrapolation; cannot certify absence of unobserved clock steps. Offline join records malformed lines and capture footer status, never turns journal receive time into causal event time. Runner performs host-progress unit tests before passive capture and offline report; new local directory only. No execution yet; persistence blocking, full provenance and actual raw artifact join remain open. Case4 frozen; kernel correction separate.


## P0-M memory transaction progress

See [working document](docs/GFX803_MEMORY_PROGRESS_P0_20261201.md). Bounded CPU copy control and offline operation lifecycle join implemented; nine-lane matrix, GPU lanes declarative only. Seven tests written, not executed. Memory transaction hypothesis remains unproven; no SDMA attribution from copy API names. Case4 frozen, kernel correction independent.


## P0-M small single-lane GPU worker source

Added gfx803_memory_progress_gpu.py, separate from CPU-only matrix runner. Four actual HIP API lanes (resident compute, H2D, D2H, D2D), max 64 KiB and eight iterations, stable/renewed allocations, pageable/pinned host variants and blocking/nonblocking API request. Explicit interactive independent-hardware acknowledgement; no automatic replay or escalation. Setup, API return, host synchronization completion, verification readback and exact byte comparison separately recorded, plus boot/run/PID/runtime maps/env. Source-written seven more CPU tests; no execution. PyTorch operations do not identify engine route; host synchronize is not independent hardware writeback evidence, fsync perturbs timing, setup includes transfers even for resident compute. Actual SDMA/compute route verification, exact runtime library hashes, independent supervisor and host observer join remain open. No launch on display RX580, no case4, no kernel deployment. User will run only when coherent handoff ready.


## Integrated memory/host observations and runtime gate

Added offline gfx803_memory_progress_join.py: matching boot and overlapping contiguous host sample intervals, explicit wall-latency threshold, data mismatch and missing-stage flags; never infers DMA engine or causal dependency from correlation. Added gfx803_memory_runtime.py: three expected SHA256s, mapped device/inode verification and streamed file hashing; GPU worker now requires expected runtime manifest before import and verifies mapped identities after initialization (not a pre-init hardware safety proof). Added CPU-only observer subprocess supervisor with bounded wait and kill attempt; uninterruptible tasks and output storage can still block, timeout is not proof of GPU/host stall. Six tests written, not executed. No automatic GPU launch, no case4 replay. Actual engine trace, precursor baseline calibration, raw historical artifact ingestion and kernel patch series remain open.


## Historical journal / SMU discriminator

See [historical audit](docs/GFX803_MEMORY_HISTORY_RCA_20261201.md). Actual retained journal scan, original fixture parser and GMC decoder reuse; EDC warning narrowed to SMU command response failure, not ECC or proven DMA failure. Exact response and PM reset propagation on deployed kernel remain open. No GPU execution; Python tests unexecuted.


## SMU7 return-path audit

See [SMU7 audit](docs/GFX803_SMU7_DPM_RECOVERY_RCA_20261201.md). Upstream smu7_enable_dpm_tasks accumulates errors but returns zero; earlier result also overwritten by default-table setup. Outer bare-metal phase2/3 return gates already exist. EDC optional unsupported versus mandatory failure classification and unwind still open; diagnostic errno-only RFC, not a deployable recovery fix. No tests or hardware execution.


## Fan-control recovery discriminator

See [fan-control RCA](docs/GFX803_POLARIS_FAN_RECOVERY_RCA_20261201.md). Operator reports full-speed fan during crashes versus roughly 80 C/40% normal load; timing unknown. Upstream fan-control flag can claim enabled on command failure, thermal start discards fan returns, Polaris fan-table fallback clears capability and returns zero. Separate valid fallback, thermal event, user control and masked SMU failure. Diagnostic-only errno RFC; no thermal settings changed, no GPU execution or case4 replay. Exact deployed source and acceptance remain open.


## Coordinated device state / historical fence origin

See [fence audit](docs/GFX803_COORDINATED_DEVICE_STATE_RCA_20261201.md). 86 post-second-reset gfx timeouts with advancing software sequences; force_completion can synthesize advancement with error status. Fixed reset masks are requested scope, not fault status. Actual hardware completion and initiating mechanism remain unknown. Historical scan executed; no GPU operations.


## Writeback query identity

See [writeback audit](docs/GFX803_WRITEBACK_RCA_20261201.md). Fixed KFD token 10 -> 100, explicit firmware write-ack request, ignored query errno; conditional late-write alias requires retirement/reuse evidence. Existing HIQ model extended, six tests unexecuted. No GPU launch.


## Completion origin weld

Exact upstream v7.3 include/linux/dma-fence.h blob ffa99b930843e2d1eaf62e042eb4716a89bd889a: status 0 pending, 1 success, negative error. Corrected VMReceipt, require explicit hardware origin for positive completion; pending does not fault, new submission revokes same-kind readiness and outstanding operations block admission. RecoveryEndpoint now requires per-chain current epoch query witness bound to live owned fence allocation; stale, freed, dirty, retired or quarantined allocation cannot certify. Reset/rebind clear query witnesses. Six additional tests written, prior tests migrated. This is conservative abstract supplied evidence, not authenticated hardware proof. GART CPU programming versus actual DMA fences, shared flush/PASID fence, dependency ordering, healthy exposed owner admission and fresh allocation registration still need correction. No tests executed, no GPU or kernel operation.


## GTT backing lifetime

See [backing audit](docs/GFX803_GTT_BACKING_RECOVERY_20261201.md). stop_cpsch frees fence suballocation despite failed unmap; pool overlap witness added to existing Owner. Actual stale write unobserved, tests unexecuted, exact deployed source and complete retirement correction open.


## GART visibility reconstruction

See [GART audit](docs/GFX803_GART_VISIBILITY_RCA_20261201.md). Existing GTT rebuild and normal IB HDP operations recovered; GART programming separated from DMA fence completion in VMReceipt. Five tests written, unexecuted. No hardware operation.


## HIQ publication cache policy

See [HIQ audit](docs/GFX803_HIQ_PUBLICATION_RCA_20261201.md). Existing WC policy and publication barriers identified; narrow FED pre-publication rollback RFC, caller batching audit and exact deployed validation pending. No execution.


## December 1 cross-incident reconciliation

See [coordinated-state reconciliation](docs/GFX803_CROSS_INCIDENT_COORDINATION_20261201.md). Raw November journal and March notes reopened; EDC after first reported stall, successful matched binary controls do not test recovery. Prioritize coherent kernel retirement and error propagation; original trigger and actual writeback corruption remain unresolved. No tests or GPU access.


## Initiating fault implementation cut

Existing SVM RFC declaration syntax corrected; userptr EFAULT restoration path distinguished from initial acquisition failure and failed quiesce. See [audit](docs/GFX803_INITIATING_FAULT_IMPLEMENTATION_20261201.md). No compile or hardware execution.


HIQ implementation: new runlist unpublished cleanup RFC dependent on FED rollback; preserve existing IB on duplicate allocation. Higher-level suspend and uninit ignore stop errors; full quarantine still required. No build or GPU execution.


KFD post-reset return RFC staged; skipped hardware reset is not retirement evidence. Early scheduler restart and device-owned quarantine remain open. No build or GPU execution.


P0 reproduction-first: see GFX803_REPRODUCTION_P0_20261202.md in docs. Strict versioned first-divergence audit and resident chain implemented in existing harness. Kernel RFC promotion frozen; tests written not executed; no GPU execution.


P0 reproduction: matched one-factor plan, reduced historical convolution-switch oracle and strict host join source-written. No tests executed, no GPU launch. Pair receipt admission and independent evidence remain open.


Repro pair receipt gate and explicit non-boot PCI identity check source-written; CPU-only handoff documented, actual independent hardware not admitted. Six tests unexecuted. No GPU or kernel changes.


P0 reproduction: local CPU acceptance 38/38, exact full-size pair oracle and synchronized single-arm observer; receipt docs/receipts/gfx803_repro_cpu_acceptance_20261202.json. No full checkout or HIP run. Independent recoverable hardware required; sole display GPU and case4 remain disarmed.


Historical shape switch arm and explicit display-risk acknowledgement, fsynced prelaunch checkpoint and durable kernel journal source-written. Reliable crash reproduction not established; no GPU execution or kernel changes.


P0 reproduction: dependent GEMM/copy chain and same-boot offline postmortem source-written. No hardware execution, reliable crash reproduction still open.


P0 runtime manifest CLI and per-scan hash deduplication; six local CPU regression tests passed. No GPU execution; case4 frozen.


P0 capture closure: strict prefix/digest and host sample scope, worker arm/PID and kernel writer gates; incident patterns require review even after payload success. Nine CPU tests source-written; no current-tree execution or GPU launch.


December 4 incident reconciled in docs/GFX803_GATE_F_HOST_MEMORY_RCA_20261205.md; global OOM and oomd selection markers added to existing parser, test source-written. Mixed HIP/Vulkan and D2H wait confirmed, causality open. No GPU or kernel operations.


Cross-runtime P0: CPU exact six-stage GEMM/copy oracle, offline HIP and raw payload comparison, sampled host memory gauges and same-boot bounded bracketing. Actual Vulkan/coupled capture adapters still open; eight tests written, no execution.


Vulkan/coupled source exporters now use pinned dashiCORE ResidentStream, exact existing tiled GEMM and real staged payload handoff. Four CPU fixtures unexecuted; no GPU launch. Route receipt admission and current-tree acceptance remain open.


December 5: [executable-freeze RCA](GFX803_ROCR_EXECUTABLE_FREEZE_RCA_20261205.md). Actual stage trace/core/journal reopened; initial loader utility compute blit wait before Vulkan setup, first logged QCM timeout before BACO, later TC4 page-zero fault. Same boot as Dec4. Reference ROCr executable freeze masks returned segment failure; narrow propagation RFC, no claim of resolving hang or safe cleanup. Exact deployed source, actual queue/backing evidence and host-sample correlation remain open. No GPU operation.
