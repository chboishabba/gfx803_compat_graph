# Unified GFX8 recovery correctness roadmap — 29 November 2026

PR #7 owns recovery; PR #8 owns operator/numerical qualification.
Case 4 frozen: no further execution, tracing activation, resets or deployment.
Historical incident evidence is not a synthetic witness.

## Historical matrix

| Incident | First supported boundary | Recovery evidence | Missing |
|---|---|---|---|
| March 20 Ollama | correct response then visual corruption; userptr get-pages -1, compute timeout | KIQ -110, BACO, VRAM loss, recurring gfx timeouts | exact userptr ordering and first command |
| March 25 Wayland | KWin gfx timeout | KIQ -110, BACO, repeated timeouts and shutdown | initiator, original dump decode |
| March 27 WhisperX | transcribe started, no end | reported reset boundary | precise first GPU operation |
| March 29 rocminfo | hsa_init 4096 before enumeration | not a reset incident | internal HSA error |
| March 30 WhisperX | variable transcribe/align boundary, copy/wait and page fault | BACO, VRAM loss, repeated timeouts | exact fence and mapping; profiler confounder |
| November 14 TopK | GPU exception; first reported KWin gfx timeout | KFD quiesce failure, KIQ -110, 88 reported soft resets, two full successes followed by faults in 2s | first stalled kernel and first internal errno |
| November 29 controls | same actual c1ad552a ELF, both capture modes complete | 25 + 15 observed KFD returns zero, no recovery tested | original state delta |

Sources: existing INCIDENT_2026-03-* notes, T1/T2 audit, reset count
receipt, original core and 29 November receipts. ComfyUI archive is a
separate numerical corruption lane; no causal identification here.

## Generation contract

A reset return is not a recovery witness. Track current generation for
hardware, queues, buffer backing, mappings, fences, invalidation,
KFD resume and fresh graphics/compute progress. Stale generation events
cannot certify current recovery. Failed quiesce is not cured by
serialization. Invalidation revokes dependent readiness; failure
blocks admission. The new finite model is a conservative abstract
acceptance contract, not a kernel patch. Existing C1b mock supplies
start/return error ordering; existing SVM interleaving model supplies
quiesce serialization counterexample; chronology parser supplies
observed reset success followed by fault, not readiness witnesses.
No arbitrary real-world recovery proof follows from bounded exploration.

## Workboard

| Gate | State / next exact weld |
|---|---|
| P0.1 cross-incident matrix | committed source summary; raw March artifacts not opened |
| P0.2 generation validity | abstract model and tests implemented |
| P0.3 C1b/SVM integration | conceptual interface mapped; executable witness adapters pending |
| P0.4 error propagation | existing C1b mock/RFC; actual partial-node cleanup, deferred remap after reset writer, caller propagation pending |
| P0.5 GPUVM | prove backing/VMID/PTE/TLB/fence freshness or explicit context rejection; kernel source weld pending |
| P0.6 exact ELF | 219 indexed, 211 decoded, 8 unknown; classify unknowns without GPU |
| P0.7 registration | 10 sort-family members, 17467 symbols, 5699 relocations; argument mapping open |
| P0.8 correction | SVM RFC not sufficient on failed quiesce; source-specific fixes only |
| P0.9 acceptance | kernel build/lockdep and independent recoverable host, blocked for display GPU |

Use existing audited source and exact runtime provenance. Earlier dd0b4030
inventory is not incident c1ad552a evidence. First original KFD errno
unknown; later qcm -ETIME distinct. Do not revive rejected pre-reset
lock reordering. Post-BACO VMID7/PASID7 TC3 fault is a recovery witness,
not an initiating-fault attribution.

CPU test: python3 -m unittest discover -s tests -p 'test_gfx803_recovery_generation.py' -v
Model receipt: python3 scripts/gfx803_recovery_generation.py
New source written; no execution acceptance yet.

## P0.3/P0.5 executable scoped witness contract

New recovery_witness module consumes abstract return-code and identity witnesses, reuses generation admission, distinguishes reset-writer deferred queue mapping from actual successful mapping, retains partial-start nodes in quarantine until explicit DMA retirement, rejects early notifier returns and failed quiescence, and tracks invalidation epochs within a generation. Scope includes boot/device/PASID/VM/queue/BO/backing/mapping/fence and fresh context IDs. Ten synthetic regression cases. This is a one-chain model; complete device-wide quantification and raw kernel-event adapters remain open. It is not a kernel patch or authenticated evidence. No physical test requested. Existing C1b model and SVM interleaving source owners unchanged. Kernel resource lifetime and lock ordering remain review blockers.

## Device-wide composition and retrospective adapters

Implemented exact declared chain inventory, common boot/device/generation domain, global reset and conservative invalidation, global monotonic event sequence and fail-closed admission across every chain. A supplied inventory is not authenticated live enumeration. New retrospective adapter reuses chronology and SVM correlation, emits negative evidence only, never readiness. Strengthened scoped witness to revoke backing on invalidation and refuse mapping while pending/quarantined. Eight device tests source-written; no execution yet. Remaining: live inventory acquisition schema, per-allocation DMA retirement identity, actual kernel lifecycle/source corrections, eight unknown CCOB members and registration argument linkage. No case4 replay.

## Source lifecycle cut — exact v7.3 review

Read actual upstream v7.3 source functions (blob identities pinned in new audit). start_cpsch executes queue mapping BEFORE allocating detect_hang_info; late allocation failure can free fence and packet manager after possible packet publication. stop_cpsch captures unmap return but still releases IB/fence/packet manager before returning that error. Therefore the existing C1b RFC's goto fail_detect_hang_buffer on execute error is **not safe to deploy** without proof of retirement. Moving allocations alone is insufficient: set_sched_resources and pm_config_dequeue_wait_counts also require publication/lifetime review. kgd2kfd_post_reset returns on first failed node, retains kfd_locked, and earlier nodes may remain started; bridge returns error, void gpu_resume drops it. gpu_recover resumes schedulers before callback and releases writer after callback. Do not simply reorder or unlock early; need lifecycle and reset-domain review including emergency, guilty-job-signaled, SRIOV and XGMI branches. New lexical source audit verifies exact v7.3 Git blobs (CachyOS differences explicitly nonaccepted), new C fixture checks 24 partial-start/exposure combinations and healthy path. Per-allocation generation retirement required; actual DMA-stop witness and kernel correction remain open. No patch deployment or GPU execution. Tests source-written, not executed.

## HIQ publication and retirement source cut

Upstream v7.3 packet manager blob 85bf1790a6c8204481af271fbb324dbefe7e84d8; kernel queue blob 3ffa081daaec16b77d9c7fb44866c8cc8a5b5c02; DQM blob 4594824985e1eff3cb1cde0726553b25ad1bab3e. kq_submit_packet checks fatal error before wptr/doorbell publication; zero means submitted, not completed. Failed submission does not itself roll back pending_wptr; later publication must be considered. pm_send_runlist retains IB after submit error. unmap_queues_cpsch drops pm_send_query_status return before fence wait, conflating submission failure with timeout. New isolated RFC preserves this errno and uses existing hang path, retains runlist; not a full repair. kq_uninitialize skips destroy_mqd if read trylock denied, otherwise discards destroy result, then frees MQD/rptr/wptr/pq and releases doorbell. Actual retirement proof must cover these allocations and all referenced runlist objects, not just fence. GFX8 dequeue-init configuration is a no-op by version guard. map_queues_cpsch can return zero without any publication (halted/empty/already active), so return zero alone not a queue progress witness. New abstract allocation identity and publication model has seven written regressions. No kernel application, source-context test, or execution claimed; actual retirement mechanism, rollback of pending pointer, stop path, outer recovery and VM restoration remain open. Do not deploy either RFC on display GPU. Case4 frozen.

## HQD activation and dirty-packet lifetime weld

Source v7.3 kfd_kernel_queue.c 3ffa081daaec16b77d9c7fb44866c8cc8a5b5c02, kfd_mqd_manager_vi.c 029572548c1494d6aaba43d82963276767072c71, amdgpu_amdkfd_gfx_v8.c dc74fa26cf022f2055e0ac6f84209448cc5c5236. VI load_mqd forwards hqd_load; GFX8 hqd_load programs registers, enables doorbell and ACTIVE then returns zero (not a progress test). kq_initialize ignores load_mqd return; do not infer an observed nonzero GFX8 load from that generic unchecked return. kq_uninitialize skips or ignores destroy, then releases queue backing. GFX8 destroy returns -EIO in reset, -ETIME on ACTIVE timeout; SDMA destroy separately polls idle. Scope HQD retirement separately from all DMA references. Implemented early exposure, active-HQD free/retire exclusion, dirty-pending reference retention, explicit rollback witness, and separate DMA retirement. Five added regression cases; corrected earlier query-status RFC diff hunk count and C newline escape. Remaining kernel weld: prove exclusive hardware retirement/reset barrier before freeing; propagate teardown status through owners, maintain quarantine across reset, prevent later publication of dirty wptr. No claim of actual driver fix, no GPU execution. Case 4 frozen.

## Owner-carrying quarantine weld

New source-level abstract owner tracks allocation identity, exposure, HQD state, pending packet dirtiness, quarantine, retirement and lifetime beyond reset generation. A reset never frees previously exposed old-generation resources. Teardown retirement demands independent HQD-inactive, pending-packet retirement and stopped-DMA assertions (external assertion only, NOT an authenticated GPU measurement), and the original allocation generation. Releasing quarantined resources is permitted only after retirement. An identity tombstone blocks reuse. Fixed earlier model flaw: unknown publication must NEVER be cleared by rollback of merely assumed unpublished packets; instead requires explicit retirement. Twelve-source + two new HIQ tests and eight owner tests written; execution pending. Existing RFCs still unsafe to deploy, because no actual driver owner/reaper, bounded memory retention policy or hardware retirement proof has been implemented. The new owner is an executable contract only, not a kernel allocator.

## Integrated admission cut — persistent owner veto

Added gfx803_recovery_assembly.py: exact declared chain-to-allocation mapping; duplicate/orphan/empty owner inventory rejected; boot/device/generation joined. Device admission requires both healthy chain state and owner current_admissible. A successful reset advances device and owner together and quarantines exposed old-generation allocations, which are never promoted by healthy new chains. Device failures conservatively quarantine every outstanding owned allocation; global invalidation also quarantines potentially hardware-exposed allocations. Inventory epoch invalidated on all accepted mutations and must be explicitly revalidated. Twelve new synthetic tests, no kernel/GPU acceptance. WARNING: supplied scope and allocation inventories can be fabricated; no live enumeration/authentication in the prototype. Public subordinate model objects are mutable, so consumers must use Assembly exclusively; these Python contracts are not Linux driver safety enforcement. The next kernel source weld still requires actual reachability/reaper for quarantined allocations, a hardware retirement barrier, and production-safe error propagation. No case4 run.

## GPUVM completion endpoint, 29 Nov

Linux v7.3 amdgpu_vm.c blob 4a63b472f68ec8e6497813bb94baaddc2a37e0cf already implements amdgpu_vmid_had_gpu_reset and emits a VM fence for flush/PASID; amdgpu_vm_bo_update tracks BO move and sync. GART blob c4c21dbbbdbf800599e6b899324a5a8d29032e05 implements GART programming and TLB invalidation, distinct from per-process VM PTEs. Do not replace the existing owner or infer these mechanisms are absent. New RecoveryEndpoint AND-welds persistent allocation owner, all device resource chains, and completed current-generation, current-epoch GART/PTE/VM flush/PASID receipts; submission alone fails. Identity includes boot/device/PASID/VMID/root PD/backing/mapping/queue. Move/rebind and reset invalidate completions; atomic endpoint reset advances VM, owner and queue generation together. 13 CPU-only regression source tests written, not yet executed; supplied receipts are NOT authenticated hardware observations. Kernel source-level instrumentation/actual completed fence provenance remains open. No display GPU test, case4 frozen.

## Internal consistency corrections

Owner.current_admissible previously allowed exposed-but-not-HQD-active unretired allocations to remain admitted: now rejects them until retirement AND release. VMReceipt now tombstones completed fence IDs within the same move epoch to prohibit reusing a single completion receipt for distinct GART/PTE/VMID/PASID operations. Three additional negative controls. Offline test execution remains unverified, and external input authentication still open.

## 30 November — superseding integrated phase/deliverables ledger

This ledger supersedes stale workboard rows and earlier permission to arm
the original case 4. PR #7 recovery head at reconciliation: 14116f88.
PR #8 numerical/operator head: 5c700d9b (not fully re-audited here).
No repeat of case 4, trace activation, reset or deployment on the display GPU.

### Dependency decision: trigger and recovery are separate P0 lanes

A reliably recurring original initiating crash is NOT a prerequisite to
source audit, independent error-propagation fixes, lifecycle correctness,
CPU fault injection, or kernel compile/static checks. It IS valuable to
causal attribution and necessary (or equivalent causal evidence necessary)
for a strong claim that the original trigger was eliminated. Physical
recovery acceptance requires a representative actual hardware fault and
fresh post-fault graphics AND compute completion without reboot; a
synthetic errno or successful reset log alone cannot qualify it.

Retain original-trigger lane in parallel. No deliberate reproduction on the
sole display card. Existing case4 receipts (ROCprof and baseline) both
completed once with correct values/indices and 25/15 observed zero KFD
returns on the exact incident ELF. Baseline still had KFD return probe
and journal follower; actual queue placement was not independently traced.
ROCprof changed queue allocation. Neither is a fault reproduction,
and two successes do not estimate crash probability or prove stability.
The workload parameters and ordinary requested queue alone are not a
deterministically sufficient explanation in these observations.

| Phase | Current delivered evidence | Exact remaining deliverable | Dependency |
|---|---|---|---|
| P0.1/R0 historical RCA | March/Nov matrix, core identity, paired controls, 1308-line journal/88 reported soft resets/2 full-success entries with faults 2s later | Recover existing original logs/dumps/loader/allocator state if available; retain unknown historical dispatch/first errno | offline, independent |
| P0.2 abstract generation | recovery_generation and tests | run and record bounded regressions | offline |
| P0.3 scoped and device integration | recovery_witness/device/evidence/assembly, SVM model and C1b mock | real capture completeness/provenance adapters; exact queue/VM/allocation universe, no fabricated readiness | offline then independent host |
| P0.4/R3 error propagation | exact upstream function audit, C lifecycle fixtures, C1b and query-status RFC | actual source patch series: HIQ publication/dirty pointer, startup/stop, destruction, owner/reaper, deferred remap, outer return propagation | source and compile independent of trigger |
| P0.5/R1 VM and hardware | recovery_vm endpoint, existing reset-aware VMID/PASID flush and BO sync identified | dependency-ordered completed fences; shared fence handling, actual VM/BO/root identity, current epoch revocation, CP/MEC/KIQ/KCQ/SDMA/BACO retirement and reinit | source first; physical proof later |
| P0.6 binary | 219 indexed, 211 decoded, 8 unknown on incident c1ad552a | classify unknown members using bounded offline decoding | existing artifacts |
| P0.7 attribution | 10 sort-family members, 17467 matching symbols, 5699 relocations; instrumented sort route | static registration argument to member mapping, compare preflight/loader/queue/allocator state, preserve ambiguity | offline, no replay |
| P0.8/R4 actual correction | three isolated RFCs, none deployable | integrated exact-target kernel patches; review resource/lock ordering, build and static checks; source-level fixes not proof of incident causality | no reliable crash prerequisite |
| P0.9/R5/R6 acceptance | historical host remains nonrecovering; newer model suites unexecuted | unified CPU regression receipt, exact kernel build/lock checks, independent recoverable hardware validation, scoped release | hardware gate blocked pending suitable independent setup |

### Kernel implementation acceptance sequence

1. Consolidate existing model contracts rather than add new standalone layers.
   Correct owner semantics to distinguish healthy active current-generation
   resources from old quarantined resources; new generation allocation
   registration and shared ownership; no free-and-admit of a required active
   chain; ordered VM dependencies; atomic invalidation of VM receipts;
   actual dma_fence status semantics (positive successful signal vs negative
   error vs zero pending), distinct submission return; support one actual
   hardware VM fence covering both flush and PASID when source proves it.
2. Source-bound HIQ publication/rollback and safe teardown transaction:
   preserve first errno, keep reachable owner across failed stop/destruction,
   require matching retirement barrier, bound quarantine without unsafe
   reclamation. Audit reset-domain writer/read locks and partial node starts.
3. Integrate outer recovery with existing hardware reset and VM mechanisms;
   do not blindly reorder reset locks or free resources when queue stalls.
   Preserve emergency, guilty-signaled, SRIOV and XGMI branches.
4. Run consolidated CPU fault-injection and exact-source patch checks,
   then compile exact CachyOS target kernel, review lifetime and lockdep.
   No GitHub CI or host GPU testing prerequisite for writing the changes.
5. Only on independently recoverable hardware and with separate explicit
   authorization: qualify representative fault recovery, compare stock vs
   patched and require fresh accelerated graphics and compute, no reboot,
   no post-reset faults, correct data and no leaked/unretired resources.
   A fault that fails to exercise the affected retirement path is not a
   qualifying positive control.

### Parallel trigger research, no new destructive executions

T0: inventory retained original March/November artifacts and paired 29 Nov
preflights; hash and join boot/runtime/module/allocator/queue identities,
preserve missing fields. Existing raw TrueNAS artifacts have not been
reopened in this reconciliation.
T1: finish offline exact-incident CCOB/registration linkage; distinguish
inclusion from execution, last observed launch from first stalled command.
T2: reconstruct state hypotheses (allocation/backing history, userptr/SVM,
fences, queue/firmware state, prior visual corruption, runtime differences)
with explicit falsifiers; userptr failure is not automatically SVM overlap.
T3: design CPU-only deterministic failure injection at actual source return
boundaries; preserve original error and ownership. This is a recovery
mechanism test, not original-crash reproduction.
T4: define independent-host capture and acceptance criteria only, no launch
commands or activation. A representative controlled fault need not be case4
to establish recovery-path behaviour; exact original trigger elimination
remains separately unqualified absent matched causal evidence.
If no original trace survives, label historical attribution unresolved;
do not block independent source correctness on unavailable evidence.

### Handoff status

Offline contracts are source-written, not all executed. Three RFCs exist:
C1b startup, SVM eviction serialization, HIQ query errno. Their context,
kernel build, integrated lifetime and physical qualification remain open
as applicable. SVM serialization alone is insufficient when quiesce fails.
No physical acceptance, no deployment, no case4 replay. This reconciliation
is documentation-only; no additional kernel code or tests executed.


## 30 November — P0-H host-progress lane

See [host progress, scheduling and completion attribution](GFX803_HOST_PROGRESS_P0_20261130.md). Host CPU saturation, per-thread starvation, CPU preemption latency, kernel lock waits, IRQ/workqueue completion, memory reclaim and I/O/NFS pressure are not comprehensively excluded. Emergency TTY usability bounds persistent total host lockup only; GPU queue preemption failure is not CPU preemption evidence. H0–H7 deliverables and falsifiers are authoritative in the linked working document. Reuse existing CPU hotspot, WhisperX pressure-control and durable heartbeat infrastructure. Extend causal state with CPU progress C, lock dependencies L and interrupt/completion progress I. Parallel P0 lane, not a prerequisite for independent kernel error-handling fixes. No reliable original crash reproduction prerequisite for implementation; case4 frozen. Raw telemetry not reopened; no tests or new capture executed.


## P0-H passive collector initial implementation

Added scripts/gfx803_host_progress.py and gfx803_host_progress_join.py plus seven CPU-only tests. Bounded procfs sampling of CPU/PSI/VM/IRQ/softirq and explicit TIDs, boot and clock anchors, bounded separate writer queue and drop counts. Offline join computes counter deltas only across contiguous same-boot samples, rejects counter resets and TID reuse, reuses incident digest. No causal verdict from counters. Writer drain/fsync can still block on I/O; use local storage, not NFS. H0 raw artifacts, PSI/IRQ delta decoding, scoped dependency events and clock alignment, H6 richer synthetic controls, overhead validation and all execution remain outstanding. No GPU or trace access. No host handoff yet. Kernel correction lane unchanged.


## P0-H counter and scoped event join

Extended existing collector with bracketed realtime/monotonic anchor; extended join with PSI cumulative microsecond deltas, vmstat deltas and IRQ/softirq per-CPU count deltas keyed by IRQ label and CPU identity. Added offline supplied-event discrimination for worker dependency, lock wait, device writeback/host completion and device nonprogress with verified host service; requires matching boot/device/dependency and explicitly monotonic intervals. Overlapping intervals are not directional causal proof; nonoverlap remains ambiguous. Clock conversion from raw historical logs and authenticated source event adapters remain open. Thirteen new regression tests written, not executed. Collector persistence may still block; no host handoff. Case4 frozen, no GPU access or trace activation.


## P0-H historical adapters and passive runner

Added gfx803_host_progress_history.py, eight regression cases and run_gfx803_host_progress.sh. Journal JSON export preserves boot and receive timestamp separately from unknown actual occurrence; heartbeat requires original preflight boot identity. Conditional bracketed wall alignment rejects inconsistent offsets, cross-boot and extrapolation; cannot certify absence of unobserved clock steps. Offline join records malformed lines and capture footer status, never turns journal receive time into causal event time. Runner performs host-progress unit tests before passive capture and offline report; new local directory only. No execution yet; persistence blocking, full provenance and actual raw artifact join remain open. Case4 frozen; kernel correction separate.


## P0-M memory transaction progress

See [working document](GFX803_MEMORY_PROGRESS_P0_20261201.md). Bounded CPU copy control and offline operation lifecycle join implemented; nine-lane matrix, GPU lanes declarative only. Seven tests written, not executed. Memory transaction hypothesis remains unproven; no SDMA attribution from copy API names. Case4 frozen, kernel correction independent.


## P0-M small single-lane GPU worker source

Added gfx803_memory_progress_gpu.py, separate from CPU-only matrix runner. Four actual HIP API lanes (resident compute, H2D, D2H, D2D), max 64 KiB and eight iterations, stable/renewed allocations, pageable/pinned host variants and blocking/nonblocking API request. Explicit interactive independent-hardware acknowledgement; no automatic replay or escalation. Setup, API return, host synchronization completion, verification readback and exact byte comparison separately recorded, plus boot/run/PID/runtime maps/env. Source-written seven more CPU tests; no execution. PyTorch operations do not identify engine route; host synchronize is not independent hardware writeback evidence, fsync perturbs timing, setup includes transfers even for resident compute. Actual SDMA/compute route verification, exact runtime library hashes, independent supervisor and host observer join remain open. No launch on display RX580, no case4, no kernel deployment. User will run only when coherent handoff ready.


## Integrated memory/host observations and runtime gate

Added offline gfx803_memory_progress_join.py: matching boot and overlapping contiguous host sample intervals, explicit wall-latency threshold, data mismatch and missing-stage flags; never infers DMA engine or causal dependency from correlation. Added gfx803_memory_runtime.py: three expected SHA256s, mapped device/inode verification and streamed file hashing; GPU worker now requires expected runtime manifest before import and verifies mapped identities after initialization (not a pre-init hardware safety proof). Added CPU-only observer subprocess supervisor with bounded wait and kill attempt; uninterruptible tasks and output storage can still block, timeout is not proof of GPU/host stall. Six tests written, not executed. No automatic GPU launch, no case4 replay. Actual engine trace, precursor baseline calibration, raw historical artifact ingestion and kernel patch series remain open.


## Historical journal / SMU discriminator

See [historical audit](GFX803_MEMORY_HISTORY_RCA_20261201.md). Actual retained journal scan, original fixture parser and GMC decoder reuse; EDC warning narrowed to SMU command response failure, not ECC or proven DMA failure. Exact response and PM reset propagation on deployed kernel remain open. No GPU execution; Python tests unexecuted.


## SMU7 return-path audit

See [SMU7 audit](GFX803_SMU7_DPM_RECOVERY_RCA_20261201.md). Upstream smu7_enable_dpm_tasks accumulates errors but returns zero; earlier result also overwritten by default-table setup. Outer bare-metal phase2/3 return gates already exist. EDC optional unsupported versus mandatory failure classification and unwind still open; diagnostic errno-only RFC, not a deployable recovery fix. No tests or hardware execution.


## Fan-control recovery discriminator

See [fan-control RCA](GFX803_POLARIS_FAN_RECOVERY_RCA_20261201.md). Operator reports full-speed fan during crashes versus roughly 80 C/40% normal load; timing unknown. Upstream fan-control flag can claim enabled on command failure, thermal start discards fan returns, Polaris fan-table fallback clears capability and returns zero. Separate valid fallback, thermal event, user control and masked SMU failure. Diagnostic-only errno RFC; no thermal settings changed, no GPU execution or case4 replay. Exact deployed source and acceptance remain open.


## Coordinated device state / historical fence origin

See [fence audit](GFX803_COORDINATED_DEVICE_STATE_RCA_20261201.md). 86 post-second-reset gfx timeouts with advancing software sequences; force_completion can synthesize advancement with error status. Fixed reset masks are requested scope, not fault status. Actual hardware completion and initiating mechanism remain unknown. Historical scan executed; no GPU operations.


## Writeback query identity

See [writeback audit](GFX803_WRITEBACK_RCA_20261201.md). Fixed KFD token 10 -> 100, explicit firmware write-ack request, ignored query errno; conditional late-write alias requires retirement/reuse evidence. Existing HIQ model extended, six tests unexecuted. No GPU launch.


## Completion origin weld

Exact upstream v7.3 include/linux/dma-fence.h blob ffa99b930843e2d1eaf62e042eb4716a89bd889a: status 0 pending, 1 success, negative error. Corrected VMReceipt, require explicit hardware origin for positive completion; pending does not fault, new submission revokes same-kind readiness and outstanding operations block admission. RecoveryEndpoint now requires per-chain current epoch query witness bound to live owned fence allocation; stale, freed, dirty, retired or quarantined allocation cannot certify. Reset/rebind clear query witnesses. Six additional tests written, prior tests migrated. This is conservative abstract supplied evidence, not authenticated hardware proof. GART CPU programming versus actual DMA fences, shared flush/PASID fence, dependency ordering, healthy exposed owner admission and fresh allocation registration still need correction. No tests executed, no GPU or kernel operation.


## GTT backing lifetime

See [backing audit](GFX803_GTT_BACKING_RECOVERY_20261201.md). stop_cpsch frees fence suballocation despite failed unmap; pool overlap witness added to existing Owner. Actual stale write unobserved, tests unexecuted, exact deployed source and complete retirement correction open.


## GART visibility reconstruction

See [GART audit](GFX803_GART_VISIBILITY_RCA_20261201.md). Existing GTT rebuild and normal IB HDP operations recovered; GART programming separated from DMA fence completion in VMReceipt. Five tests written, unexecuted. No hardware operation.


## HIQ publication cache policy

See [HIQ audit](GFX803_HIQ_PUBLICATION_RCA_20261201.md). Existing WC policy and publication barriers identified; narrow FED pre-publication rollback RFC, caller batching audit and exact deployed validation pending. No execution.


## December 1 cross-incident reconciliation

See [coordinated-state reconciliation](GFX803_CROSS_INCIDENT_COORDINATION_20261201.md). Raw November journal and March notes reopened; EDC after first reported stall, successful matched binary controls do not test recovery. Prioritize coherent kernel retirement and error propagation; original trigger and actual writeback corruption remain unresolved. No tests or GPU access.


## Initiating fault implementation cut

Existing SVM RFC declaration syntax corrected; userptr EFAULT restoration path distinguished from initial acquisition failure and failed quiesce. See [audit](GFX803_INITIATING_FAULT_IMPLEMENTATION_20261201.md). No compile or hardware execution.


HIQ implementation: new runlist unpublished cleanup RFC dependent on FED rollback; preserve existing IB on duplicate allocation. Higher-level suspend and uninit ignore stop errors; full quarantine still required. No build or GPU execution.


KFD post-reset return RFC staged; skipped hardware reset is not retirement evidence. Early scheduler restart and device-owned quarantine remain open. No build or GPU execution.


P0 reproduction-first: see GFX803_REPRODUCTION_P0_20261202.md in docs. Strict versioned first-divergence audit and resident chain implemented in existing harness. Kernel RFC promotion frozen; tests written not executed; no GPU execution.


P0 reproduction: matched one-factor plan, reduced historical convolution-switch oracle and strict host join source-written. No tests executed, no GPU launch. Pair receipt admission and independent evidence remain open.


Repro pair receipt gate and explicit non-boot PCI identity check source-written; CPU-only handoff documented, actual independent hardware not admitted. Six tests unexecuted. No GPU or kernel changes.


P0 reproduction: local CPU acceptance 38/38, exact full-size pair oracle and synchronized single-arm observer; receipt docs/receipts/gfx803_repro_cpu_acceptance_20261202.json. No full checkout or HIP run. Independent recoverable hardware required; sole display GPU and case4 remain disarmed.


Historical shape switch arm and explicit display-risk acknowledgement, fsynced prelaunch checkpoint and durable kernel journal source-written. Reliable crash reproduction not established; no GPU execution or kernel changes.


P0 reproduction: dependent GEMM/copy chain and same-boot offline postmortem source-written. No hardware execution, reliable crash reproduction still open.


## December 4 mixed-runtime incident

See [December 4 reconciliation](GFX803_GATE_F_HOST_MEMORY_RCA_20261205.md). Two earlier global OOM kills and Firefox oomd selection separate from later compute timeout/BACO. Core repeats D2H host wait signature; exact application source confirms native proposal plus PyTorch guards and CPU staging. No pure Vulkan exclusion, no first stalled dispatch or contemporaneous pressure witness. Prioritize offline original stack/spec/dump and stage-scoped mixed-runtime discrimination; preserve recovery and throughput goals. No GPU or kernel operations.


December 5: [executable-freeze RCA](GFX803_ROCR_EXECUTABLE_FREEZE_RCA_20261205.md). Actual stage trace/core/journal reopened; initial loader utility compute blit wait before Vulkan setup, first logged QCM timeout before BACO, later TC4 page-zero fault. Same boot as Dec4. Reference ROCr executable freeze masks returned segment failure; narrow propagation RFC, no claim of resolving hang or safe cleanup. Exact deployed source, actual queue/backing evidence and host-sample correlation remain open. No GPU operation.

## December 5 — utility AQL / user-queue destruction cross-layer cut

Source pinned to ROCm/rocm-systems 7da43026e4f2ef7600433c38c820732f7a205d22, not yet established as deployed. GpuAgent::InitDma (amd_gpu_agent.cpp blob d8d0713c361b869f0432335e5a2085d0ad691b5d, 938–1060): BlitDevToDev always uses compute on QueueUtility; BlitDevToHost also uses QueueUtility when compute-selected (GFX8 defaults to no user SDMA but flag overrides exist). Loader cache invalidation uses QueueUtility too. December 4 D2H and December 5 loader blit therefore have a concrete common *queue role* candidate, not necessarily the same queue instance or initiating cause. D2H engine, actual process/queue/PASID and route still need incident ELF/core attribution. Earlier source gate Vulkan activity and same-boot residual state remain confounders.

AqlQueue source blob 220aef73709c07712f76efd0fbef44c5f4565687: StoreRelease/StoreRelaxed (482–498) adds release fence, then sfence and hardware doorbell store on native non-DTIF/non-DXG path. No hardware acknowledgement. ExecutePM4 (1613–1753) serializes shared IB, writes header last; GFX8 slot contains INDIRECT_BUFFER followed by RELEASE_MEM with AQL event index, advances RPTR and invalidates header. Host waits for RPTR > write_idx, optionally writes in_signal itself. This differs from ordinary blit kernel completion signal; do not generalize RPTR progress to completion of every compute packet. PM4 cache invalidation not reached in December 5 core. No blanket cache flush proposed.

P0-B concrete status/lifetime loss across layers:
- Linux v7.3 kfd_chardev.c blob 344da6c0e96ad548202a4bb4bcc67d535c61a5de, 492–506: ioctl returns pqm_destroy_queue result.
- kfd_process_queue_manager.c blob 4fe40e9fcfc8b3b9d9e655b08ab81300cfcf8a1b, 518–586: unrefs BO VAs before DQM destruction; on -ETIME/-EIO proceeds with buffer/resource cleanup and queue-slot removal, returns original error; other errors may exit earlier. Need actual retirement proof, including reset_wavefronts handling and deferred references.
- kfd_device_queue_manager.c blob 4594824985e1eff3cb1cde0726553b25ad1bab3e, 2816–2913: deallocates doorbell, marks inactive and runs execute_queues_cpsch; -ETIME sets reset_wavefronts, but path then removes queue and frees MQD before returning retval. Need determine whether existing recovery fences guarantee physical retirement; failure code alone does not prove stale DMA actually occurred. Do not blindly retry a destroy after kernel consumed queue ID.
- ROCr libhsakmt/src/queues.c blob b51cf2392dbeff715493e0a41a97c8b2af3272ea, 920–940: on failed destroy ioctl returns HSAKMT_STATUS_ERROR without free_queue; successful path frees its queue record.
- KfdDriver::DestroyQueue blob 483ef67a8dba6dcd765fa9e5005e0a96d181f9b5, 477–483: translates non-success to HSA_STATUS_ERROR.
- AqlQueue::Inactivate 737–746: active_.exchange(false) BEFORE destroy; error checked only by assert, discarded, unconditional SUCCESS. In release builds this masks failure and a later inactivate sees inactive. Destructor 357–411 ignores result, frees scratch, signals, descriptor/ring and PM4 IB. hsa.cpp blob 1dae13f3a9fc24919f7dafacfc9b81eda10054e7, 806–815: hsa_queue_inactivate ignores Inactivate return as well. Runtime::HwExceptionHandler blob 13eb2ac039fd76a550304162d13dc3125e84f044, 2357–2397 defaults to abort; no evidence this user-mode destructor ran during captured abort.
- Therefore error semantics must distinguish logical queue removed, queue still present, and physical retirement verified. Neither restoring active_=true on every error nor retrying destroy nor merely propagating errno is sufficient. Reuse existing recovery_owner/assembly quarantine contract rather than introduce independent ownership. Kernel DQM/PQM owner must retain all potentially referenced allocations and prevent doorbell/queue-ID reuse until explicit retirement; thunk and ROCr must preserve failure/ownership through API and destructor, and block new admission on uncertain state. Need process-death/FD-close path and actual buffer-reference lifetime review before source patch promotion. This is a source-level conditional hazard, not proof that the actual incident executed these branches.

Controlling order: P0-A original core/ELF and devcoredump join -> identify first nonprogressing AQL packet or shared scheduler/memory state -> narrowly correct initiating defect; P0-B kernel+thunk+ROCr destruction/retirement -> whole-device generation and fresh graphics/compute acceptance. No new abstract framework, kernel or runtime patch applied; no GPU reproduction. Workstation artifacts not accessible here; exact deployed patch inventory still open.

## Whole retirement transaction: normal destroy and MMU exit

Linux v7.3 source rechecked: kfd_process_queue_manager.c 4fe40e9fcfc8b3b9d9e655b08ab81300cfcf8a1b (83–102, 219–245); kfd_device_queue_manager.c 4594824985e1eff3cb1cde0726553b25ad1bab3e (3091 onward); kfd_process.c 0a7c1900da959370b3d0a10e3827a2357d5911fe (1294–1347, 1397–1450). process_termination_cpsch removes scheduling entries, executes unmap/runlist, attempts wave reset if needed and reset-domain trylock succeeds, then frees MQDs despite error. Wave reset return and actual retirement need verification. kfd_process_dequeue_from_device discards termination result and sets already_dequeued. MMU notifier calls dequeue and pqm_uninit before returning, with explicit comment that exit_mmap can free process memory thereafter. Later process worker flushes reset-domain workqueue and signals eviction fence; this is not a status-bearing physical-retirement proof and is after early queue releases. Abnormal ROCr abort makes this lane particularly relevant, but actual incident branch execution and deployed source remain unverified.

Reuse Assembly/Owner, not a separate retirement owner. RetirementReceipt and Assembly.retire_transaction now perform atomic declared-chain release on a staged Owner, requiring exact allocation set, original generation, current assembly epoch, boot/device, closed submissions, inactive HQD, retired packets, stopped DMA, revoked MM access, retired mappings and identifiers. Missing/stale witnesses reject without partial mutation; success invalidates inventory and does not itself admit fresh workloads. Four test methods added; not executed. This is supplied-witness CPU model only: existing per-allocation retire/free API still exists, declared chains do not authenticate shared backing closure, and this is not a production gate. No claim that a boolean or a reset workqueue flush authenticates hardware.

Production weld sequence:
1. DQM/PQM close producers under existing locks; detach scheduling without relinquishing MQD, doorbell, BO VA, ring, signals, scratch, IB, PASID/VMID and page ownership. Account for shared objects as dependency closure, not disjoint chain sets.
2. Distinguish logically removed vs still registered vs physically retired; preserve status through thunk and ROCr, never blind retry. Retain device-owned references independently of dying userspace. Ordinary destroy and MMU exit must share retirement owner.
3. Before MMU notifier returns establish no further access to released MM, by verified retirement or verified isolation with required page pins and IOMMU/GPUVM invalidation/drain. Quarantining only kernel BOs is insufficient. Do not wait on a reset worker under a lock it needs, or defer unpinned user pages beyond notifier return. Audit reset lock ordering and actual page-reference semantics first.
4. Publish a reset result with generation, affected resource closure and physical retirement evidence; skipped, failed or partial reset is not success. Release eviction fence only when its semantic contract is satisfied. New queues/graphics require existing device/VM recovery admission after retirement, not merely generation increment.
5. Replace individual release bypasses in production, including direct process exit and FD-close paths; prove shared-reference completeness, failure atomicity, bounded progress or safe offline device state. Compile exact CachyOS and Schaka source stack; CPU fault injection first, independent recoverable hardware only for physical acceptance. No kernel/runtime patch applied or GPU run. P0-A raw core/ELF and devcoredump join remains independent and open.


## Shared-reference retirement closure (December 5)

Assembly now accepts many-to-many declared queue/allocation references, computes the least connected bipartite component, requires the receipt to name the complete component and exact allocation union, stages all releases atomically, refuses legacy individual assembly retire/free, and prevents reuse/admission of retired chain identities. Source 8ca179cc; regression sources c5000e3a. Conservative component retirement, not selective per-edge release. Old allocation generation and current assembly epoch remain distinct. Underlying Owner is still an abstract mutable object; this is not a security boundary against direct internal mutation. Mixed allocation generations in a component are conservatively refused by the current single-generation receipt. Fresh chain registration/replacement and authenticated native inventory remain required. Tests written, not executed. No kernel changes or GPU commands.

P0-B.2–B.7 remain open: native DQM/PQM retained references; MMU isolation and lock order; independently acquired generation-bound physical evidence; HSAKMT/ROCr disposition and teardown; fresh graphics/compute; LILA recovery consumption. Evidence adapter 41605f7d emits negative/advisory handoff only; never issue physical clearance from model booleans. Preserve independent memory-safety and availability boundaries.


## Native retirement observation and MMU safety cut

Reference v7.3: kfd_queue.c acquire_buffers reserves VM root BO, obtains queue backing BO and VA references for wptr/rptr/ring/EOP/CWSR; unref_bo_vas decrements queue_refcount under VM root reservation, release_buffers puts BO refs and SVM CWSR reference. PQM destroy unrefs VAs before DQM destruction. Keeping the BO alone does not preserve its GPU translation or all reachable user pages. amdgpu_vm.c blob 4a63b472f68ec8e6497813bb94baaddc2a37e0cf, amdgpu_vm_bo_unmap moves valid mapping to vm->freed; software removal does not itself demonstrate completed PTE invalidation and DMA drain. Do not reorder PQM calls alone: failure after DQM destruction needs idempotent ownership and exact logical disposition, and holding VM reservation across DQM operations risks lock inversion.

DQM execute_queues_cpsch takes reset-domain read trylock and calls unmap_queues_cpsch, which itself tries read lock for active runlist. Inactive scheduler/runlist returns zero without physical observation. Wave reset scans PASID mapping, can fail to find VMID, and calls wave_control_execute. GFX8 implementation blob dc74fa26cf022f2055e0ac6f84209448cc5c5236, lines 542 onward, writes SQ_CMD under grbm_idx_mutex and returns zero without independent drain acknowledgement. Do not promote a wave issue return into retirement. amdgpu_amdkfd.c blob ca5860e493a605306a7668808a37f22e33196df9: GPU reset requested asynchronously only when policy allows, reset work discards recover return. Workqueue flush cannot certify reset success or isolation. No wait in MMU notifier added: reset worker/eviction/MMU dependency cycle not discharged.

Native source RFC patches/linux/gfx803-retirement-observation-rfc.patch (fb533300, c326e910, 85ff5b4a) propagates wave-control issue errors, retains reset_wavefronts on failed issue, logs failed/skipped process termination and reset request, reports reset worker return without claiming physical proof. It preserves existing cleanup semantics, so NOT a memory-safety fix. Source hunks constructed against reference, no compile or deployment. LILA recovery remains blocked.

Next actual native weld: device-owned lifetime record must transfer BO and VA reference ownership plus MQD/doorbell, page-table/VM identity and all reachable pinned pages before process teardown. Require reset writer/queue closure synchronization and verified physical drain or isolation BEFORE MMU return; after that deferred release may occur outside notifier. Use existing queue buffer refs, VM reservations, reset-domain and generation owners; no global reset wait under DQM or notifier, no blind retry or leak-only substitute. Device exit also frees full GTT pool, so a suballocation quarantine alone cannot close lifetime. Native release must not occur on skipped/failed reset or unverified wave kill. P0-B.2/B.3 not closed. P0-B.4 status observation partial, positive physical witness open. P0-B.5–B.7 unchanged. No GPU commands, CI or physical acceptance.

### 5 December — independent LILA supervisor-fault handoff

LILA PR #5 commits 831de901 and 9ed5c54b introduce independent durable supervisor-fault sidecars before terminating a still-live child and retrospective inter-child journal cursor checks. The existing recovery evidence adapter now consumes either the unresolved lease state or an exact supervisor-fault sidecar via --lila-fault. The previous attempt ID is deliberately not promoted to actual child identity. Capture and retain all sidecars alongside state.json and original journal evidence. Output is negative/advisory only, no generation, inventory, retirement or recovery clearance. Native retirement owner and continuous host/coredump observation remain open. No GPU commands, CI or resets.


## Explicit AQL disposition and GFX8 dequeue preconditions

Pinned ROCr 7da43026e4f2ef7600433c38c820732f7a205d22: AqlQueue::Inactivate is the only use of active_.exchange, but the former implementation discarded DestroyQueue status after assert. RFC patches/rocr/gfx803-aql-inactivation-disposition-rfc.patch (5a23c46a) serializes explicit inactivation with a per-queue mutex, caches first status and returns it through public hsa_queue_inactivate. No blind retry of ambiguous destroy. This is not a complete destructor fix: ~AqlQueue still ignores Inactivate and releases scratch/signals/ring/PM4 IB; GpuAgent::ReleaseResources clears runtime queue pools, GWS and scratch, and internal destructors bypass explicit API. Need coordinated retained agent/runtime ownership and callback/teardown lock review before deployment. A successful explicit return remains software status, not physical proof.

Linux v7.3 amdgpu_amdkfd_gfx_v8.c blob dc74fa26cf022f2055e0ac6f84209448cc5c5236, kgd_hqd_destroy 391–493: comment specifies safe IQ timer and no pending request before dequeue. Both bounded polling loops currently log timeout then break and proceed to WREG32(mmCP_HQD_DEQUEUE_REQUEST,type). RFC patches/linux/gfx803-hqd-dequeue-safety-rfc.patch (b173f679) returns -ETIME without issuing dequeue if either safety predicate fails; unwinds IRQ/preemption/queue lock and records observed register. This is conditional source defect, no incident-specific evidence this branch executed; particularly relevant to direct HQD destruction/recovery, not proof of original HWS utility queue hang. Do not deploy separately: callers including destroy_queue_nocpsch_locked still release resources on error. Existing GFX8 kgd_set_pasid_vmid_mapping at 87 polls ATC update status without timeout, assumes no outstanding mapping; another progress hazard, no timeout patch until callers preserve mapping disposition and VMID reuse. GFX8 SDMA destroy checks context idle then clears doorbell and re-enables ring; cannot infer global DMA isolation. Existing hqd_is_occupied compares active plus queue address; false does not establish entire physical queue inactive.

PQM explicit destroy (518–586) drops queue VA refs before DQM, even if subsequent DQM refuses (e.g. debug -EBUSY). Moving unref after destroy alone would need cleanup phase persistence and prevent second DQM destroy when later VM reservation fails. Native owner must distinguish registered, detached/uncertain and physically retired, including per-resource release progress; no new software flag alone establishes physical retirement. Process termination/pqm_uninit still releases BO/VA resources; device-wide ownership and MMU isolation remain decisive. Retain native gates rather than treating RFCs as independent repairs.

Both new RFCs: exact old-side reference context and hunk length checks 3/3 each; not git apply, compile, tests or hardware acceptance. P0-B.5 partial source RFC, P0-B.2/B.3 still open, B.4 status only, B.6/B.7 unchanged. P0-A remains open. No GPU execution, CI or deployment.


## Native GFX8 GTT retention (December 5)

PR #7 native retention RFC d881188f, patches/linux/gfx803-gtt-retirement-retention-rfc.patch, extends the actual KFD device-wide GTT suballocator rather than a second model. Under existing gtt_sa_lock, uncertain HWS unmap/execute or HWS hang latches the device's GTT pool; subsequent kfd_gtt_sa_free transfers the allocated descriptor to the device retained list without clearing allocation bits; allocations refuse -EIO; reset does not clear the latch. The free return denotes descriptor ownership transfer only, not physical retirement. No automatic positive release exists. Existing device fini still frees parent BO and descriptor list; this remains unsafe to promote absent device removal isolation proof. Scope is GFX8 HWS paths; reset read trylock refusal can latch even during ordinary reset, deliberately refusing availability until proper isolation/recovery authority. The RFC is a native containment implementation, NOT a complete fix or standalone deployment candidate. The DQM->GTT lock order is already used by stop_cpsch but all reverse/callback/reset paths still need lockdep audit. It does not cover references freed before fault recognition, every direct map publication, no-HWS, all queue owners, or MMU isolation.

Exact source context and hunk size/nonoverlap check executed: 12/12, against v7.3 kfd_priv.h 435bf26929680c8a6e5e730de45427f377948add, kfd_device.c 586e640f13dcec27ed1d8da3ddc19f7fa4875e99, kfd_device_queue_manager.c 4594824985e1eff3cb1cde0726553b25ad1bab3e. Not git apply/compile. Source donor checks: kfd_mqd_manager_vi.c allocates CP MQD through GTT; kfd_mqd_manager.c 9b7859a77950efc5176500698abcb6f79ec807cd kfd_free_mqd_cp dispatches GTT or separate BO; HIQ/SDMA descriptors instead reference dqm->hiq_sdma_mqd. kfd_kernel_queue.c 3ffa081daaec16b77d9c7fb44866c8cc8a5b5c02 releases rptr/wptr/EOP/PQ through GTT; kfd_packet_manager.c 85bf1790a6c8204481af271fbb324dbefe7e84d8 releases IB through GTT. DQM fence also GTT. Thus pooled CP MQD, kernel ring/pointers/EOP/IB/fence transfers converge at one actual owner. No claim all hardware references covered.

Remaining closure: shared HIQ/SDMA parent MQD, SDMA slot/doorbell and pre-SOC15 queue-ID coupling, process doorbell BO, actual queue BO and VA holds, VM/PASID and pinned user-page references. kfd_doorbell.c fdcf7f2d1b5b41002215cdae24c569f549290a11 releases kernel doorbell bitmap and process doorbell BO independently; DQM pre-SOC15 doorbell_id is queue_id. Must close these producer/reuse paths under the same device authority and establish MMU isolation before notifier return; retaining GTT does not solve it. Need native generation/physical receipt to retire old ranges and safely reopen allocator; no boolean bypass. P0-B.2 partial actual native retention RFC, B.3 open, B.4 status only, B.5 partial explicit status, B.6/B.7 no positive authority. P0-A unchanged. No tests, CI, GPU execution, or deployment.


## Native doorbell and SDMA identifier retention

Continuation eba09934 publishes the existing GFX8 GTT uncertainty latch via WRITE_ONCE for native admission readers; 5468944d adds patches/linux/gfx803-doorbell-retirement-retention-rfc.patch, stacked after the GTT retention RFC. Reuse the existing kfd_dev owner and gtt_sa_lock. Preallocate process-doorbell transfer record before exposure. On already-latched teardown, move the original pinned BO reference to retained_process_doorbells, null the process owner pointer, do not allocate/unpin in that branch. Normal path keeps existing BO release outside gtt_sa_lock. Device fini warns and drains list at existing removal boundary; this is NOT verified isolation and must be replaced/guarded before promotion. Kernel doorbell bitmap allocation and clear, process doorbell acquisition/mapping, PQM creation and queue ID clear, DQM SDMA slot allocation/release and runlist mapping consult the same latch. SDMA slot release moved after HWS outcome in destroy_queue_cpsch and process_termination_cpsch, so a latched HWS failure prevents slice reuse; ordering changes in those functions are not separately qualified on other ASICs. Shared parent MQD allocation itself is still freed at device uninit; not a parent ownership transfer. Existing mapped MMIO and already in-flight creators/updates can bypass these admission checks; READ_ONCE is not atomic lifecycle exclusion. Healthy-to-fault release race, fault-before-latch, no-HWS and direct producer/update routes are still open. PQM queue BO/VA and user-page ownership unchanged. No new MMU waits or purported isolation authority. The stacked RFC is not independently deployable, and cannot clear the LILA fault latch.

Executed sequential old-context application, exact hunk lengths, positions and nonoverlap checks: GTT 12/12, doorbell/identifier 23/23. Source references v7.3 kfd_priv.h 435bf26929680c8a6e5e730de45427f377948add, kfd_doorbell.c fdcf7f2d1b5b41002215cdae24c569f549290a11, kfd_process_queue_manager.c 4fe40e9fcfc8b3b9d9e655b08ab81300cfcf8a1b, kfd_device_queue_manager.c 4594824985e1eff3cb1cde0726553b25ad1bab3e. Not git apply, compilation, lockdep or hardware validation. Remaining controlling weld: close submission and mutation admission under actual owner locks; retain queue BO/VA and shared parent references, prove no access to released MM via physical drain or verified isolation, then commit generation-bound release and fresh graphics/compute admission. Both original P0 endpoints open. No tests beyond source context checks, CI, GPU or deployment.


## Native queue BO/VA transfer and HWS logical disposition

RFC fa6b115a, 2acd092b, patches/linux/gfx803-queue-buffer-retirement-retention-rfc.patch, stacked after GTT and doorbell RFCs. Preallocate queue retention record in kfd_queue_acquire_buffers for GFX8, before exposure, free on acquisition failure; use existing init_queue properties copy. Retain original per-field BO references and existing VA queue_refcounts, take DRM file reference, record PASID/queue ID, transfer under gtt_sa_lock to device retained_queue_buffers for covered already-latched paths. Route explicit destroy, PQM uninit, and create ioctl failure through transfer; do not drop GFX8 queue VA references before DQM destroy. Existing acquisition rollback preserved. VA reservation failure after detach latches uncertainty and transfers. No positive drain or release of retained queue records; device fini warning is not isolation. Unresolved device-removal leak/lifetime means NOT deployable. Scope no-HWS and other callers/CRIU must be audited; existing ring update still drops old refs before DQM update, and healthy-to-fault race remains. Follow-up 69435418 patches/linux/gfx803-hws-logical-disposition-rfc.patch records logical detach in HWS destroy path and uses that marker for GFX8 PQM failed destroy cleanup rather than interpreting -ETIME/-EIO. Failed pre-detach keeps PQM queue and refs; no physical proof follows from marker.

GPUVM source v7.3 amdgpu_amdkfd_gpuvm.c d66881684ee56416d1bc1b0d23c9249138032f39 lines 1277–1290: queue_refcount rejects normal attachment unmap; free memory 1909 onward refuses mapped memory but otherwise detaches, DMA unmaps and unregisters userptr/HMM. kfd_process.c 0a7c1900da959370b3d0a10e3827a2357d5911fe 1115 onward: process worker tries unmap/free for outstanding allocation handles without checking outcomes before removing handles; later svm_range_list_fini, PDD teardown, eviction fence signal (earlier), runtime autosuspend and PASID lifetime are distinct. Retaining a DRM file and BO is not sufficient to keep kgd_mem/attachment, PTE, pins or arbitrary reachable user memory safe. Must close process-wide ownership before MMU callback returns, not simply delay release worker or hold mm_count. Do not add wait-for-reset under notifier/locks without proving dependency ordering. Remaining shared parent HIQ/SDMA, in-flight admission and mutable queue updates, native MMU isolation, generation receipt, physical release/readmission and runtime destructor closure. Positive LILA clearance remains disabled.

Executed sequential source application checks against pinned v7.3 for four retention RFCs in order: GTT 12/12, doorbell 23/23, queue buffers 12/12, logical disposition 3/3; 50/50 exact context/positions/counts/nonoverlap. Not a kernel build or actual git apply check; other RFC combinations not verified. No GPU execution, CI, reset or deployment. P0-B.2 advanced but open; B.3–B.7 still open; P0-A unchanged.


## First bounded LILA run: operational cold-start route (December 5)

Do not couple first bounded learning acceptance to the unfinished general same-boot native retirement proof. The existing physical recovery handoff remains negative/advisory; no same-boot clearance. Independent read-only scripts/gfx803_cold_boot_admission.py at 0d320de39ff19073bfd14c0de2fe3bf878b74c3d (blob 1adf0b305f9fbb852b40f753df13cf50eddc4daa) evaluates a separately operator-attested cold power cycle, new boot identity relative to all fault inputs, AMDGPU binding, KFD/render presence, current boot journal start/device evidence, matched reset/fault refusal, exact fault and journal digests. This is a limited operational candidate for monitored acceptance, not proof of power removal, physical isolation, native retirement or hardware readiness. Tests 1ef43d4c. Independent local exact-byte checker compiled and 13/13 CPU predicate cases passed; no GPU commands or actual operator-host admission. LILA PR5 62449771 consumes the pinned checker through its lease and provides a host-only and monitored first-run entrypoint with fixed existing source and throughput policy. Preserve incident artifacts before power cycle; do not deploy any uncompiled recovery RFC; no automatic retry/reset. Same-boot P0-A and P0-B native resource ownership, isolation and recovery remain open and independent of this one bounded run. No claim crash prevention. No CI or workstation changes.


## Process-wide eviction disposition and MMU callback contract

Native RFC 0da9f4c5, patches/linux/gfx803-process-eviction-disposition-rfc.patch, stacked after four native retention RFCs. HWS DQM evict_process_queues_cpsch tests existing GFX8 uncertainty latch under DQM lock before nested qpd->evicted shortcut; restore_process_queues_cpsch refuses before count/state mutation and repinning. kfd_process_evict_queues preserves first observed latched error across later devices, does not clear is_hws_hang for that owner, and avoids restoring previously stopped owners following observed uncertainty. Whole-process restore prechecks all device latches, with per-DQM guard. Does not solve atomic multi-device admission, non-HWS routes, a fault arising during rollback, or errors before uncertainty is latched. No global synchronization proof. Exact sequential old-side context, positions, lengths, nonoverlap checked 55/55 (12 GTT, 23 doorbell, 12 queue buffers, 3 logical disposition, 5 process eviction) against v7.3; not compiled or deployed.

Critical independent memory boundary: amdgpu_hmm.c a7d13e337d8468796537f7ee68c4d41d7724cf1b lines 112 onward amdgpu_hmm_invalidate_hsa discards amdgpu_amdkfd_evict_userptr result then returns true. GPUVM d66881684ee56416d1bc1b0d23c9249138032f39 lines 2517 onward increments evicted_bos and schedules restore after failed quiesce (except ESRCH); worker 2821 onward mutates invalid user pages and validates mappings before resume, so rejecting resume alone cannot secure old backing. SVM kfd_svm.c d7f2ff5c8f024ad71c1fd9b6d074fb548ae078ab lines 2093, 2604, 2698: failed quiesce logged but restore scheduled / unmap continues / notifier returns true. Existing T1 SVM two-notifier ordering RFC is separate and not physical isolation. kfd_process.c 0a7c1900da959370b3d0a10e3827a2357d5911fe lines 2062 onward previously overwrote early EIO with subsequent device status; release worker 1307 signals eviction fence after workqueue flush, not verified retirement. PQM dequeue 83 onward discards process_termination result. 
Linux include/linux/mmu_notifier.h a11a44eef521e979ecf1716b63fa8af217a0f9d0 lines 265 onward specifies cessation of SPTE use upon return and false only if sleeping required in nonblockable interval. mm/mmu_notifier.c df69ba6e797f76ff4e399ba7283f6c1e20ccf6ca lines 488 onward WARN_ON(blockable) then continue if callback false. Thus a return-false patch cannot protect pages in blockable invalidation, and a void release callback cannot refuse MM exit. Must obtain actual physical drain or isolation before return; alternative page retention must cover every reachable page, translation and outstanding access, not just queue BOs. Need prove ordering of reset/domain locks, notifier and GPUVM reservations; no synchronous reset wait added. No fabricated native isolation witness, no eviction-fence success on unknown retirement. Remaining B.2/B.3 whole-process ownership and physical isolation, B.4–B.7 authenticated retirement/restore and runtime integration. No CI, kernel build, GPU run or deployment. Operational cold-start LILA path remains separately pinned and is not blocked on this RFC research.


## Physical isolation candidate and GPUVM userptr restore disposition

Native RFC 5751092b, patches/linux/gfx803-userptr-restore-disposition-rfc.patch: extend existing amdkfd_process_info notifier_lock owner with sticky userptr_quiesce_error, preserve first failed userptr quiesce (including ESRCH, not physical isolation), refuse nested-success and automatic restore scheduling, check before worker starts and before invalid-page list mutation, refuse final resume after observed error, refuse CRIU resume and suppress known-failed reschedule. Applies to all KFD userptr clients, not only GFX8; not independently deployable. Existing HMM blockable callback still returns true and must establish actual isolation; a worker already outside notifier_lock may mutate backing; other eviction paths, SVM, exit, process-wide admission, physical drain and requalification remain open. This is containment of known failure, not physical safety. Exact v7.3 source contexts/positions/lengths/nonoverlap 9/9 executed, no compilation; disjoint files from five-patch 55/55 retention stack (do not infer full RFC stack compiles). Source amdgpu_amdkfd.h 1b7dc0d3963b80f79881bda5a9bc4d387b7b4aef and amdgpu_amdkfd_gpuvm.c d66881684ee56416d1bc1b0d23c9249138032f39.

Physical cut: PCI/IOMMU v7.3 drivers/iommu/iommu.c pci_dev_reset_iommu_prepare (4034 onwards) reuses blocking domain and removes PASID attachments, but explicitly returns zero without blocking for !pci_ats_supported || !dev_has_iommu. pci_dev_reset_iommu_done is void, reattaches domains, warns on DMA alias siblings, and may fail; cannot use these return values as isolation or restoration certificates. Actual RX580 topology/ATS, active translated vs identity domain, RID aliases and DMA reachability not established. PCI pending transaction check drivers/pci/pci.c d79d2ee4ac69b325ab0b05aab5d0fc4d18b5e410 4398 onwards checks PCI_EXP_DEVSTA_TRPND, not a complete posted-write or GPU memory-drain witness; non-PCIe returns success. pci_clear_master is void. Do not introduce these operations inside notifier or issue them on sole display GPU as an experiment. vi.c e926d09128e0b0d92ea3c4b8ec2d2188c23f9456 869 onwards PCI config reset clears then reenables bus master on CONFIG_MEMSIZE read != all ones, not a physical retirement receipt; 957 onwards BACO distinct. gmc_v8_0.c 64ebedc595b5005bd32963d3d9513b27e1031849 581/617 flush callbacks write invalidate request (PASID variant reads response once), no status-bearing wait; 928 GART disable writes registers, no independent drain; 1224 is_idle omits VMC1_BUSY checked by wait_for_idle at 1236; do not equate idle or a register write with complete memory isolation. Whole physical cut requires close all submissions, prove RID/PASID/alias coverage and host-visible outstanding-access drain, hold isolation across MMU return and old-generation release, then explicitly qualify fresh generation; absent hardware/firmware semantics do not invent witness. Prefer existing IOMMU blocking-domain owner where supported, not new reset waits. Need exact deployed source and actual hardware capability evidence before choosing isolation implementation; no hardware probe, CI, compilation or deployment. P0-B.3/B.4 remain open. Cold-start LILA path remains independent.


## Operator visual observation — accelerated desktop corruption versus clean VT

Operator clarifies the symptom is predominantly pink/green patterned noise across the display, not merely distorted window geometry. The latest occurrence included a differently coloured rectangle. Ctrl+Alt+F2 reaches a clean, usable Linux VT. This is operator testimony, not a pixel capture or a timestamped hardware receipt; exact temporal relation to first timeout/BACO/VRAM loss and behaviour when switching back remain unknown. Do not infer a particular plane, allocation, pixel format, address or defective VRAM chip from colours/rectangle. A clean VT establishes that some display path and host interaction remain functional at observation time, not that accelerated graphics, all VRAM or physical retirement are healthy. Console backend and PCI owner not yet verified. An Intel iGPU/fallback path must not be silently excluded without actual framebuffer/connector evidence.

Join to preserved Dec4 and Dec5 incidents (docs/receipts/gfx803_antigravity_display_reset_20261204.json, docs/receipts/gfx803_x369_display_reset_20261205.json): first recorded compute timeout precedes recovery failures and reported VRAM loss; the Dec5 userptr resume failure follows the first timeout. Linux v7.3 reference amdgpu_device.c 9269e780feb730d881697b0663318718c777d98a, amdgpu_device_check_vram_lost at 2577 and reset path at 5156 onward check GART reset sentinel and increment VRAM-loss counter; does not independently prove every VRAM byte is lost or establish pre-reset physical VRAM fault. amdgpu_display.c 59ea338b554c400acc838e392f0232e937cbb933 converts GFX6 tiling flags to framebuffer modifiers at 943 and 1428. Candidate post-reset failure: stale accelerated scanout surface contents, BO/VA ownership, tiling/pitch/format or presentation context; separately investigate initiating CP/HQD and GPUVM/userptr progress loss. Do not equate symptom cause with first queue failure.

At next naturally occurring symptom, if VT responsive, preserve photo and timing, /proc/fb, /sys/class/graphics/fb*/name and device symlinks, tty0 active, DRM connector identity, existing kernel/devcoredump receipts and userspace reset logs. Read-only existing exported metadata, no forced GPU submission, VRAM readback, reset, register pokes or modeset experiment. Distinguish whether VT-to-desktop return remains noisy or restores presentation, if observed naturally; do not deliberately repeat on a wedged device. Capture pre/post-reset ordering and framebuffer ownership before choosing fixes. Desktop coexistence remains acceptance requirement; headless optional diagnostic only. No driver change, build, execution or recovery clearance.


### Pre-reset visual onset, retained journal reinspection and DMA distinction

Operator now reports patterned corruption begins before reset, F2 VT remains usable, returning to KDE leaves noise, and Antigravity has a reply ready after reboot. Timing is operator recollection, not synchronized visual trace; agent response availability does not independently prove uninterrupted local CPU execution or GPU progress (remote generation/persistence possible). March 20 Ollama incident note already records pink/green checkerboard near end of good reply, repeated init_user_pages failures (-1), comp_1.3.1 timeout and BACO. March 25 Wayland note already records readable emergency shell and glitch returning to KDE. These are historical notes quoting logs, not newly accessed raw March journals. Actual November 14 raw kernel-previous-boot.log blob c26f8b400618dcbbd95916c2495b4848578742b6: first recorded gfx timeout 12:39:28 KWin, failed preemption/quiesce/restore/userptr resume, KIQ -110/KCQ disable, BACO and VRAM loss 12:39:29, TC3 read fault page 201327104 VMID7 PASID7 12:39:32 after reset. Actual Dec5 morning LeechTransformer docs/receipts/x369_gate_f_5012be2a_20261205/kernel.jsonl blob 9f2d721d9e13a3d37971861cde62b23be190ab39: QCM timeout 569671594020 us; GART reenable 569671868866; VRAM loss 569671869801; reset success 569672230032; TC4 page-zero read VMID6/PASID1610 569679090807; two unsupported screen format RA24 errors 569689735040/569689744014 (RGBA8888 per DRM fourcc, not proof wrong format used); TaskCon~ller segfault 569700043014, identity unverified. No pre-reset VM fault recorded in this interval; neither post-reset fault proves initiating DMA corruption. Dec4 and Dec5 evening raw logs remain off repo, only committed compact receipts accessible. Loader synchronous DmaCopy reference is compute AQL BlitKernel on QueueUtility, not SDMA; doorbell publication, packet fetch, memory transactions, signal retirement are distinct; no evidence of wrong destination or a physical SDMA engine failure. Prior GFX7/8 queue size and SDMA callback source audit receipt documents concrete compatibility issues but no incident callback invocation or exact build identity. Reprioritize P0-A shared queue publication/progress, userptr/BO backing and VM mapping lifetime, cache visibility, actual DMA/compute-copy route; P0-B stale surfaces and generation retirement. Do not infer bad VRAM chips, causal doorbell write, or vendor deprecation rationale. Need original raw evening journal, devcoredump and exact deployed binary/patch provenance; no new workload, driver patch or clearance. Desktop coexistence remains required.


### P0-A: hardware-specific memory extent and kernarg lifetime

Operator suspects buffer overrun from pre-reset patterned display corruption. Dec5 morning TC4 page-zero protection fault is a READ at 569679090807 us, 6.860775 s after reported reset success, VMID6/PASID1610, raw status 0x0C048004; existing decoder bitfield not unique PTE cause, new exact fixture 17c14bef. A mapped out-of-bounds write may corrupt another region without fault; null/stale pointer, wrap, stale PTE, invalidated code/data are competing explanations. No pre-reset write or damaged BO identity recovered. Antigravity response available after reboot is consistent with host process termination triggering agent processing; no inference of uninterrupted GPU progress or exact local agent timeline.

Hardware contract: Linux v7.3 gmc_v8_0.c 1083-1093 VM adjustment with 40-bit maximum, 40-bit MC and PTE physical address masks, DMA_BIT_MASK(40); do not apply a 40-bit mask directly to all host/HSA virtual pointers (apertures and mapping are separate). kfd_device.c 190-250 pre-SOC15 4-byte doorbells, SOC15 8-byte, CWSR capability separately conditional; actual deployed topology, firmware and source/build identity required. AMD GCN3 ISA and LLVM AMDGPUUsage memory spaces specify flat and buffer operations, wave64 and generation-specific queue aperture source; cannot infer object bounds from an exposed virtual address or reported API success. Use deployed code-object ISA, actual GPUVM mapping and per-object bounds; no blind truncation or hardware flag changes.

Native RFC d5736e03 patches/rocr/gfx803-blit-extent-admission-rfc.patch against amd_blit_kernel.cpp blob 94958c0cafd6c0735755fc1908adad78079b4733 in ROCm/rocm-systems 7da43026e4f2ef7600433c38c820732f7a205d22: reject nonzero null copy extent or unrepresentable exclusive end before both synchronous fast-copy and async paths, reject fill count multiplication wrap and endpoint wrap, invalid CU count before division/multiplication, dependency barrier count computed without addition overflow or uint32 truncation, reject oversized/non-power-of-two ring reservation before AddWriteIndex (no abandoned packet reservation). Generic host arithmetic guards, not physical VA translation, full allocation validation or GPU lane proof. No wait/release/retirement change. Six source contexts matched and applied in memory; not ROCr build. Standalone C++17 reproduction of exact helper text compiled with -Wall -Wextra -Werror, 262152 assertions passed including 512x512 near-end grid. Committed tests 7041664c extract helper from patch and reproduce reservation alias. Entire repository suite not run.

Concrete conditional counterexample from same reference file 671-686, 736, 868-878, 954-961: reservation_lock covers AcquireWriteIndex and RecordBlitHistory but is released before ObtainAsyncKernelCopyArg. Per-BlitKernel kernarg pool has one slot per queue capacity, independently advancing masked counter (562-566). For capacity N >=2 power of two, packet 0 reserves first and pauses before kernarg allocation. Other same-instance async producers reserve packets 1..N-1 and obtain slots 0..N-2. Packet 0 obtains slot N-1 and publishes. CP consumes packet 0 only (RPTR=1). Packet N can now reserve legally (N+1-1=N) and obtains slot 0, overwriting arguments referenced by unconsumed packet 1. Executed CPU schedule witness N=2,4,64,256, all four collide. This does not depend on whether RPTR certifies kernel completion because packet 1 is not even consumed. Actual reachability requires N overlapping/reserved same-instance async operations, valid scheduling and device behavior. Captured loader copy is synchronous under lock_ and uses BlitDevToDev, while async H2D/D2H use separate BlitKernel owners (amd_gpu_agent.cpp 1046-1056, 1168-1171, 1280-1283); do NOT attribute the incident to this counterexample. Same utility queue does not imply same kernarg pool. Next weld: inventory actual queue capacity, concurrent publishers and all async/fill owners; bind kernarg allocation and argument bytes to exact packet identity, ensure completion-gated retention until last possible device read; packet-index selection or serializing publication alone does not establish full retirement. Do not add timeout or free after RPTR alone. Add native lifetime repair only after checking completion semantics, shared queue ownership and failure path. Also audit existing Segment::Copy whole-range validation (loader/executable.cpp 819+) versus unchecked SegmentCopy return and direct RegionMemory::Copy (327+) and callers before broadening RFC. Next prepublication contract: src/dst allocation identity and actual extents, every vector lane access and signed/unsigned carry, mapped pages and backing generation, packet and kernarg lifetime. No device run, CI, deployment or LILA semantic changes. Current fault lease remains blocked; desktop coexistence required.


### Reset persistence discriminator (P0-A backing corruption versus P0-B reconstruction)

Correction to earlier sentinel-only interpretation: Linux v7.3 amdgpu_device.c blob 9269e780feb730d881697b0663318718c777d98a:2577 amdgpu_device_check_vram_lost returns true on sentinel mismatch, but also unconditionally assumes loss for LEGACY/LINK/BACO/MODE1 during reset even if sentinel matches. VRAM-loss log alone is not independent evidence of pre-reset corrupted VRAM or measured loss of every byte. vi.c:957 calls DPM BACO reset, not a host memory restart. amdgpu_gtt_mgr.c:269 iterates existing BOs, calls amdgpu_ttm_recover_gart; amdgpu_ttm.c:1047 rebinds existing TTM backing, not content verification. Thus a hypothetical mapped OOB write into host-backed command/descriptor/staging memory can survive ASIC reset and its contents may be reexposed through restored mappings. A separate possible mechanism is loss of VRAM-only surfaces while surviving desktop objects still refer to them; identical visual symptoms need not imply identical physical bytes or continued original overrun. amdgpu_vm.c:554,590 and amdgpu_job.c:451 already reject stale generation jobs and regenerate VM state; do not assert blind old-job replay. amdgpu_device.c:5180-5250 includes userq post-reset, DRM client resume and IB ring tests; finite ring test success does not certify all application contents or cross-runtime ownership. No captured allocation/PTE mapping or pre-reset write identifies an overrun, and different GPUVMs normally isolate unrelated allocations: cross-process corruption would require shared backing, invalid translation/lifetime or other bypass, not merely an ordinary shader OOB within its own mapped VA space. Distinguish same-context valid neighbor corruption, shared backing, host memory persistence and independently failed recovery. Highest-value non-GPU diagnostic is exact deployed allocation/packet/descriptor bounds and ownership join against already captured core/devcoredump and raw journal, with pre/post-reset generations. Existing fault latch unchanged; no driver changes or new tests.


### Operator recovery discriminator: SDDM restart usually restores desktop

Operator reports SDDM restart fixes visual corruption most of the time; no synchronized restart journal, exact command, session teardown proof, or post-restart compute receipt yet. Combined with clean F2 and corruption persisting on return to KDE, this strengthens a session/context/backing/presentation reconstruction hypothesis for P0-B, not an initiating overrun proof. Restart changes multiple variables (old clients terminate, DRM file lifetime, new allocations/context/VM and modeset/presentation); do not infer a unique faulty BO, successful full GPU recovery, or cleared KFD fault. Linux v7.3 amdgpu_drv.c d9d794a7db96482e56339b5855b08b02788527a4:3125-3126 binds DRM open/postclose; amdgpu_kms.c 7c081b338fe2e50db9c96406796d7e05842152f7:1577-1623 finalizes context manager, delays PASID release against reservation, finalizes VM, drops PD/BO-list references when DRM file closes. amdgpu_ctx.c d53259a5b82f6b0a148f60aba084efbf6cfd30f7:590 reports VRAMLOST on generation mismatch. These are software cleanup routes, not proof that all old device accesses ceased, particularly when other clients or shared BO references remain. SDDM restart can provide fresh graphics objects even if original KFD process/queue remains unusable. At a naturally occurring incident preserve existing artifacts before any user-chosen session restart; capture same-boot kernel and SDDM journal interval, process/session identities before/after, reset events and visual result, distinguishing successful vs failed attempts. Do not force restart of active desktop, launch GPU probe on blocked boot, or auto-clear LILA lease. Desktop coexistence remains the target. No new driver changes, tests, reset or workstation access.


### Operator confirms same-boot compute after graphical-session reconstruction

Follow-up operator testimony: ROCm compute works again after restarting SDDM and logging back in. This adds a positive historical operational discriminator beyond clean F2 and visual desktop recovery. It is not a measured acceptance receipt: workload, duration, exit code, exact restart command, old KFD client termination, device/boot identity and kernel interval are not independently captured. Do not infer every incident recovers, or clear the current blocked LILA lease. The observed recovery route may include final close of session-owned DRM/KFD clients, reconstruction of userspace/runtime state and mappings, fresh BOs and modeset, and possibly additional driver recovery events; exact minimum sufficient boundary unknown. Prioritize source and retained log comparison of successful session teardown/relogin versus unsuccessful BACO-only recovery; isolate per-client versus device-global resource ownership, check delayed destruction and live shared references, and distinguish new-context progress from proof of retirement of old DMA references. Reuse the existing native owner/VM/generation/retirement machinery rather than requiring an additional reset by default. A future independently admitted recovery acceptance needs same boot/device, original fault and complete kernel interval, old client disposition, fresh graphical and compute context identities, actual bounded successful computation, and no new fault; positive operational evidence remains distinct from authenticated physical retirement. Do not deliberately submit on a blocked boot to obtain this. No new GPU action, code patch or hardware acceptance here.


### Retrospective session-recovery audit — actual retained log bytes

Reopened November14 kernel-previous-boot.log blob c26f8b400618dcbbd95916c2495b4848578742b6 (1308 lines) and Dec5 morning LeechTransformer kernel.jsonl blob 9f2d721d9e13a3d37971861cde62b23be190ab39 (79 rows), plus Dec4/Dec5 evening compact receipts and March notes. November: KWin PID1877 first timeout 12:39:28, same PID TC3 VM fault at 12:39:32 after reset(2) success 12:39:30; PlasmaShell PID1902 TC3 fault 12:39:55. After second reported reset success(62) 12:40:55, 86/86 explicit gfx timeout process attributions are PlasmaShell PID1902; 86 gfx timeout and 86 soft-reset reported successes, zero compute timeout lines in that segment (not proof of compute recovery). First/last post-second reset timeout 12:40:57/12:43:59, 182s apart. No SDDM/logind/session markers in retained kernel subset. Dec5 morning: reset(39) success at +0.636012s from QCM timeout, wedged +0.748232s, TC4 page-zero read attributed to PlasmaShell PID2493846 at +7.496787s, same PID explicit gfx timeout +9.545259s, later TaskCon~ller thread segfault +28.448994s (identity unknown), last gfx timeout +55.807924s. Zero SDDM/logind/session markers; does not cover demonstrated successful session restart. Existing reset chronology and incident correlation tools remain owners; no new duplicate parser needed. Dec4 and Dec5 evening raw system journals are explicitly retained off-repo, as are prior host journal boots. Need join successful SDDM stop/start and old/new graphical-session PID/DRM lifetime with monotonic kernel reset/fault interval, actual ROCm workload receipt, boot ID, and last fault; capture both successful and unsuccessful historical restarts if available. Important distinction: successful user-reported session replacement versus repeated resets with same affected PIDs is a strong discriminator for recovery, not proof of context-only cause or initiating OOB. No positive same-boot clearance, no new reset/launch, no code change. 


### 5 December — paired SDDM recovery discriminator (negative compute control)

New operator-provided local journal correlation, preserved in docs/receipts/gfx803_sddm_recovery_discriminator_20261205.json (6c35bf0d). Same boot c8aac9e2, A: Dec4 18:34:03.982 reset success, 36 subsequent gfx timeouts; Dec5 09:02:54 SDDM restart replaces session1 with session6, fresh KWin2493835/PlasmaShell2493846; no additional reset or gfx timeout for ~72min. Next reported ROCm child2555379 fails QCM fence at 10:15:11.732 during executable-freeze internal compute copy. B: GL_CONTEXT_LOST after reset, first SDDM restart 10:15:23, three login failures with destructive queued stop/start transaction, PlasmaShell2493846 requires SIGKILL 10:16:03.293, KWin stops 188ms later, Firefox exit 10:16:08.053, last gfx timeout 10:16:11.641, second restart succeeds 10:17:30 session11. No further faults/reset until 13:32:53, no compute probe. Previously unidentified TaskCon~ller segfault identified by local report as Firefox content PID2495820, not proof of host DMA corruption. Raw system log bytes not retrieved; treat as operator report, preserve full local logs. Prior operator-reported successful relogin ROCm runs remain conditional. Graphics recovery demonstrated in report, automatic compute recovery refuted as universally sufficient, neither physical retirement nor original overrun proved. Do not claim PlasmaShell continued issuing actual packets solely from context-loss logs or that killing PlasmaShell alone sufficed.

Native reference v7.3 amdgpu_device.c 9269e780feb730d881697b0663318718c777d98a:5664 success log is in scheduler resume before 5815 calls GPU resume; 5685 discards KFD post-reset return. Existing gfx803-kfd-reset-return-rfc.patch already addresses bare-metal result propagation, not physical startup proof. kfd_device.c 586e640f13dcec27ed1d8da3ddc19f7fa4875e99:999-1049 explicitly leaves existing processes evicted until termination, restarts DQM and decrements kfd_locked only on successful node starts; 1081 stop return ignored. DQM 4594824985e1eff3cb1cde0726553b25ad1bab3e:2159 stop frees fence/HIQ/IB after failed unmap; active_runlist false assigned on successful unmap at 2739, initialized false at 2017, not cleared by stop or start. 2117 start sets sched_running true, ignores execute return; execute at 2766 needs reset read trylock while reset writer held. Conditional stale logical runlist: failed unmap leaves active_runlist true, stop frees old backing, start recreates packet manager/fence without clearing active_runlist, first execute outside reset may attempt unmap against newly initialized HIQ or skip map based on stale bit. Not established in deployed incident; prove actual owner lifecycle, old process teardown and state, don't blindly clear bit or release backing. Existing GTT retention/HIQ query errno/startup RFCs cover pieces but not safe post-reset transition with physical retirement. Next weld: exact deployed source/build, generation-tag active runlist/HIQ/fence and independent scheduler-start/first fresh submission status; preserve old resources on uncertainty; authenticated physical retirement or isolation then fresh runlist admission. Audit all stop/start callers, no automatic retry/reboot or SDDM requirement. No new driver patch, build, tests, workload or clearance. Current PR reported mergeable=false before this update; resolve upstream overlap before deployment. Current fresh boot reported clean by operator, but do not use a repeated full Gate F as RCA repair.


### Firefox CPU write-fault discriminator — P0-A/P0-B

The Dec5 10:15:40.181 post-reset segfault (thread2495871, operator-correlated Firefox content PID2495820, parent2494310) is a separate CPU memory fault from TC4 GPU page-zero read. Raw kernel receipt LT 9f2d721d9e13a3d37971861cde62b23be190ab39 reports address 0x4f30ce00018, IP 0x7efc5a2e83a0, SP 0x7efc38f824e8, error 0x6 in libc.so.6. Linux v7.3 arch/x86/include/asm/trap_pf.h: X86_PF_WRITE and X86_PF_USER set, X86_PF_PROT clear; user-mode attempted write, non-present-page classification, not an observed DMA write. arch/x86/mm/fault.c show_signal_msg emits fault address/IP/SP/error and following opcode dump where available. First retrieve full local same-boot journal context and coredumpctl metadata for PID2495820 (thread ID differs), Firefox minidump if retained, original executable/libc build IDs, mappings and registers; decode exact instruction/effective address, determine pointer provenance and allocation/mapping lifetime. Check whether victim mapping was DMA-accessible/shared with graphics process, not just similar address numerals across distinct address spaces. An ordinary compute shader OOB into its own mapped neighbor does not establish cross-process overwrite; stale GPU mappings, erroneous DMA destination or reused host pages are conditional bridges. Also steelman independent Firefox heap/lifetime failure in context-loss/IPC/teardown. Timing is +28.449s from initial QCM timeout, after BACO and context-loss; cannot prove initiating cause from this witness. Existing ring/kernarg conditional counterexample and bounds RFC remain distinct. Prioritize passive artifact analysis over a new workload; no core bytes accessed or new driver changes, no GPU launch, no lease clearance.


### Firefox fault opcode recovered from original kernel receipt

Committed actual offline disassembly receipt docs/receipts/gfx803_firefox_avx_fill_fault_20261205.json at 4b43eb0c. Retained LT kernel.jsonl blob 9f2d721d9e13a3d37971861cde62b23be190ab39 rows68-69 include Code bytes and fault marker. Local GNU objdump executed on exact 64-byte snippet (no instruction execution); IP 0x7efc5a2e83a0 is c5 fe 7f 07, vmovdqu YMMWORD PTR [rdi],ymm0. Surrounding entry vmovd xmm0,esi; mov rax,rdi; cmp rdx,32/jb; vpbroadcastb ymm0,xmm0; cmp rdx,64/ja; first store [rdi], second [rdi+rdx-32]; vzeroupper; ret. Memset-shaped AVX path, normal entry implies unsigned n in [32,64], not directly observed registers or exact symbol/build. Both store ranges [0,32),[n-32,n) contained in [0,n); failure on first store, not tail. Fault address 0x4f30ce00018 within page at offset24, consistent with invalid starting destination, not proof of RDI value without registers. Immediate invalid destination/extent or lifetime more specific than loop exceeds requested size; prior GPU overwrite could still cause corrupt destination, or independent Firefox teardown/use-after-free. Do not infer DMA from CPU store. Need core/minidump, exact libc and Firefox build, caller and destination allocation/shared GPU backing. Reverified second evening incident compact receipt blob 02afdf3f6b117ded3103925e9924dd1104acea9a; 993a55c already ancestor content retained; raw evening system log and Python core not accessed. Current PR pre-cut head eec1b743 mergeable=false; LT f2ceb26f mergeable=true. No GPU actions, driver deployment or current boot clearance. Prioritize prevention and KFD ownership weld rather than another unchanged full Gate F.


### Priority correction — Firefox is secondary, native GPU ownership controls P0

Operator reports Firefox also fails under heavy CPU load and recalls earlier oomd attribution. Preserve the decoded CPU fault receipt as incidental evidence only; neither a GPU DMA overwrite nor direct oomd causation of this particular SIGSEGV is established (oomd normally sends SIGKILL). Existing host-pressure/OOM history is a confound and potentially an eviction trigger, not a demonstrated initiating GPU fault. Do not spend the controlling implementation cut recovering Firefox cores or proving cross-process host corruption. P0-A returns to actual GFX8 queue/ring bounds, copy/fill allocation extents, kernarg completion-bound ownership, packet publication/cache visibility, and GPUVM/userptr backing lifetime under concurrent consumers. P0-B retains generation-bound HIQ/runlist/fence retirement and fresh KFD startup; measured SDDM graphics-only recovery is independent. Prioritize actual native producer fixes and bounded local CPU validation before further physical acceptance, preserve KDE coexistence and 900 tok/s contract. No new GPU operation, driver patch, test or lease clearance in this priority correction.


### Controlling execution plan — prevention first, independent recovery qualification

Re-read exact retained November kernel log c26f8b400618dcbbd95916c2495b4848578742b6 and Dec5 morning kernel.jsonl 9f2d721d9e13a3d37971861cde62b23be190ab39; no explicit ring overflow or SDMA timeout establishing initiation. November first gfx timeout precedes KFD userptr/restore/quiesce failures; Dec5 morning QCM precedes reset and TC4 page-zero read +7.496787s. March20 historical note repeated init_user_pages failure before comp timeout; Dec4/Dec5 evening compact receipts preserve first comp timeout, later recovery failures. Dec5 evening new boot rules out prior BACO stale state as necessary cause of all initiating failures. Host OOM 15:39/15:55 and oomd 18:04 precede Dec4 18:34 GPU timeout, not contemporaneous pressure proof. SDDM graphics recovery and failed next KFD child remain separate. Firefox secondary.

P0-A1 exact-source reconciliation: use existing gfx803_kfd_doorbell_audit.py and gfx803_rocr_loader_offline.py against retained CachyOS release tree/module, Schaka ROCr binaries, Mesa/RADV and firmware build identities; do not repeat original-binary provenance already established. Reference kfd_queue.c blob 15eeaaebbbcd754acf317dc0833be128ec988839:251 GFX7/8 AQL ring BO expected PAGE_ALIGN(queue_size/2); existing release receipt has half-size validation patch source and callback stubs. Need actual logical packet capacity, doubled virtual ring extent, two physical aliases, RPTR/WPTR units, MQD programmed size, 32-bit doorbell semantics and alignment at both ends; do not mistake intended alias for overflow. Resolve PR7 merge conflict, retain existing patches and exact receipts.
P0-A2 native copy/argument owner: verify aligned/misaligned/fill GFX8 lane accesses incl phase boundaries, carries and vector tails; enforce live intended allocation extents, not just uintptr arithmetic; correct independent kernarg reservation and retain until last device read/completion (not RPTR alone). Audit same-instance async/fill and shared utility queue; synchronous loader incident not proof of conditional ring alias. Reuse extent RFC and tests, fix only source-supported defects.
P0-A3 native lifetime: join queue, PASID/VMID, BO/VA, userptr backing, generation and completion; prevent published refs being freed/reused under eviction; verify actual firmware/cache visibility semantics. Preserve native runtime throughput. CPU negative controls: wrap, alias, off-by-one, stale generations, concurrent reservation, partial failure, invalid map/owner, no release on unknown retirement. Build exact patched ROCr and kernel offline; no CI.
P0-B in parallel: finish existing HIQ/GTT/doorbell/resource retirement and KFD post-reset propagation stack; reconcile runlist epoch, retained scheduler backing and first fresh queue activation. Never blindly clear active_runlist or assume reset/SDDM proves retirement. Keep same-boot readmission blocked until independent qualified evidence.
Run gate: no unchanged full Gate F as RCA fix. After native build and CPU/source acceptance, on independently admitted healthy boot use existing bounded stage-scoped matched HIP/Vulkan/coupled controls (KDE remains active for production; independent non-display-only diagnostic worker cannot be used on sole display GPU). Instrument exact native packet/alloc/ownership boundaries with bounded receipt history, stop at first divergence or fault; no artificial OOM, auto retry or reset. Retain 90s bound, original B64/T16/parallel2, route/sign and >=900 target tok/s; progress from exact failing preflight to split resume equivalence, step8 and 64/128/256 only on clean accepted receipts. No claim of current workstation readiness; no hardware or code patch/build/test in this retrospective plan. Latest checked LT f2ceb26f mergeable=true; gfx52af5186 mergeable=false before roadmap append.


### Native implementation handoff — integrated source RFC series

User assigned source changes and PR reconciliation here, local build and run to operator. Schaka donor 8fdcf7b1 pins rocm-systems 2b22ab01 for legacy doorbell/double-map; actual installed binary/source equivalence not asserted. Donor reports double-map fixes queue-size floor but silent hang persists. Do not reapply donor mirror or legacy doorbell patch, do not apply abandoned queue-size cap or retry/proceed-on-timeout workaround.

Native commits: f00c804d composes eight Linux v7.3 retirement/HIQ/observation/startup RFCs (65 original hunks, 56 combined across 9 files; ambiguous restore context matched the named CPSCH function), refuses fresh scheduler start on latched uncertainty and retains stop backing on latched failure. e880b8b1 adds 4 exact KFD alias checks after integrated patch, requires both legacy AQL halves same bo_va/offset/flags and exact extent before queue acquisition. 94f8cbdf/72b6647b Schaka ring guards clamp before narrowing, cap stored span at representable power-of-two, check page alignment and metadata addition and allocation failure. 5d0aad97 known tracked allocation requested-size guard, no invalid known extent fallback to host copy, checked fill multiplication, all Segment::Copy status propagation and loader destination bounds. 5252c3e1 blit extent and stride headroom, bounded pool with private trailing AQL barrier retirement signal and original public dispatch completion unchanged; no reuse on ring consumption or timeout. 5862893e retains loader shadow and destination allocations on copy failure and releases unpublished load error allocations. 9199b88f nonduplicating series manifest, cfd625e8 local staged git-apply tool. Reference context replay: 54 Schaka donor hunks across 8 files before loader-disposition supplement, 56 combined KFD +4 alias +4 SVM, and 17 standalone HIQ/HQD/userptr/reset-return hunks. Source checks executed through connector, not whole C/C++ build or installed tree application. Latest raw API at e880b8b1 returned mergeable=true/clean and base equals merge base, behind=0. No merge to master. Full local staging script not executed against installed source.

Important boundaries: RFC stage, not deployable safety certificate. Unknown raw pointers, physical PTE/cache/lane correspondence, whole device/parent teardown, HMM/SVM isolation and races, queue update prior backing, actual agent/runtime teardown honoring failed blit Destroy remain open. Private barrier semantics/performance require qualification; it may reduce throughput, no assertion of 900 tok/s preservation until measured. KFD latch remains conservative and can refuse same-boot recovery; don't blindly clear it. Exact source builds, tests and physical acceptance remain outstanding; do not authorize sole display GPU deployment or clear current fault lease on these RFCs alone. No LILA semantics changes, no GPU operation, no CI.


### Native continuation — bounded reservation, shutdown preflight, retained ring owner (6 December)

Original integrated handoff fffa635b verified clean. Exact Schaka donor ROCm/rocm-systems 2b22ab0195cc1461cd9abf3b969e9dd7c10af350 and Linux v7.3 source reopened, no new incident attribution. df7635f6/c7bb7e82 adds bounded CAS before AQL write-index publication: snapshot read/write, reserve only within available capacity, reject ambiguous 64-bit rollover, return without publishing a reservation on capacity failure, cancel only the unpublished private kernarg slot. No timeout authorizes cancellation after CAS. 2-second capacity budget is a conservative RFC policy; shared queue producers outside BlitKernel and synchronous completion waits are separate obligations. d2db20e7/ef2cccd9 adds per-blit host submission gate and non-destructive final-shutdown preflight before callbacks, sanitizer purge, loader destruction and global pool release. Busy synchronous producer or unretired signal returns failure; process runtime becomes terminal, singleton ownership retained, normal public API admission/reinitialization refused. Unexpected late destroy failure stops remaining teardown without pretending earlier cleanup was rolled back. Assumes callers quiescent at final shutdown; no full global API rundown, forced SDMA qualification, external AQL destruction or process-exit physical isolation claim. No retry or reset clearance.

28ccfe1e adds KFD old-ring ownership: original gfx8 AQL ring geometry retained in queue, same-ring suspend/resume/priority and disable/re-enable preserve existing BO/VA refs, nonzero changed geometry refused before old ref drop. DQM rechecks retirement latch under its lock, stopped non-HWS update no longer reports success for tracked queues, failed tracked update latches uncertainty. Pinned ROCr Suspend/Resume/SetPriority all pass unchanged ring_buf_ and ring_buf_alloc_bytes_. Deliberate limitation: live AQL geometry replacement is not supported by this RFC; full old/new migration remains open, no initial queue-size cap. 476dd935 orders all three new RFCs in the manifest.

Exact context replay executed against fetched pinned donor plus relevant previous hunks: 6 new ring hunks, 16 runtime preflight hunks, 7 KFD update hunks (33 applicable preceding integrated KFD hunks); context overlap corrected before manifest update. Isolated C++17 compilation and execution of copied exact new TryAcquireWriteIndex method against fake queue: eight assertions passed (zero/oversize, wrap/exact capacity, full timeout unchanged index, CAS contention, rollover refusal, concurrent nonoverlap, inconsistent snapshot). e447cbfd commits extraction-based reproduction test; full test wrapper and complete donor build not executed here. No GPU opened, no CI, no installed-driver mutation. Complete source staging, native ROCr/kernel compilation, KFD parent/device teardown and HMM/SVM physical isolation, global API rundown, user AQL destructor/inactivation and callback lifetime, synchronous device wait, actual deployed source equivalence, and hardware/900 tok/s acceptance remain outstanding. Do not treat source RFCs or isolated stub checks as permission to deploy on sole display device or clear blocked boot.
