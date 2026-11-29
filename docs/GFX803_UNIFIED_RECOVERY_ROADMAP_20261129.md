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
