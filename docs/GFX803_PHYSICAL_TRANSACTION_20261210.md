# Polaris native retirement transaction (G2/G3)

> **Controlling priority correction (15 December):** [Evidence-first delivery cut](GFX803_EVIDENCE_FIRST_DELIVERY_CUT_20261215.md) supersedes earlier P0 assignments. Comprehensive physical teardown is frozen research, not a compatibility delivery gate. Retain historical receipts and excluded candidates; no new admission.

**Current status pointer (10 December 2026):** the [audited 19-deliverable roadmap](GFX803_DRM_NATIVE_CRASH_P0_20261208.md#verified-current-phasedeliverable-ledger--controlling-status) owns phase status. Both Linux reference profiles are complete at unchanged pins (31 DRM/208 hunks and 30 joined/304 hunks); full ROCr qualification reference composition is now complete (14 base/287 + disjoint FMM/21 = 15/308). Older scoped statements that DRM replay remains outstanding or a prior historical build was never executed are superseded by that audit. Physical and native C3/C4 exits remain open; the source evidence below is retained. The 2015 AMD readback rationale is confirmation of the earlier 37328586 cut, not a new discovery or a Polaris-specific physical completion proof.

## Source-grounded inventory, not a live ownership receipt

Linux v7.3 `drivers/gpu/drm/amd/amdgpu/vi.c::vi_set_ip_blocks` registers the following path for Polaris10/11/12/VEGAM. The RX580 configuration, actual registered instances and active objects must be independently enumerated on the target before treating this as complete. Every row requires both exclusion of new publication and proof that previously issued accesses ceased; a fini return, idle-looking status, or cleared status.hw alone is not such proof.

| Native owner or path | Backing and access obligations | State |
|---|---|---|
| VI common and powerplay SMU | PCI/platform, power/reset and firmware lifetimes | Actual power-domain coverage open |
| GMC8.1 | VMID/PASID, GPUVM, GART, PT and translations | Fresh hardware translation completion open |
| Tonga IH | Interrupt ring, writeback, deferred handlers and firmware writes | Independent owner and completion open |
| GFX8 / KFD | graphics, compute, KIQ, HQD, MQD, rings, doorbells, IBs, fence/writeback | Several software seals/refusals; all-writer hardware exclusion open |
| SDMA3.1 / TTM | copy/migration, direct and VM-less submissions, writeback, source/destination | Independent writer and backing closure open |
| Optional VKMS or DC | display state, scanout, cursor, pin and imported BO lifetimes | Actual selected path and access cessation open |
| UVD6.3 and VCE3.4 | firmware, command/feedback rings, media buffers, pending accesses | Independent cessation and backing closure open |
| Cross-IP DRM/KFD/TTM/DMA/IOMMU | userptr pages, SG, IOVA, GTT/VRAM, dma-buf imports/peers, process/file/device lifetimes | Independent retention plus physical release authority open |

Source anchors: Linux v7.3 vi.c, gmc_v8_0.c, tonga_ih.c, gfx_v8_0.c, sdma_v3_0.c, uvd_v6_0.c, vce_v3_0.c, display/amdgpu_dm/amdgpu_dm.c; variant registration must be joined to actual callbacks in the native build. Mandatory notifier and parent teardown paths cannot be solved with a refusal at an optional free alone.

## Single transaction, not independent success flags

1. Acquire real lifetime references to the exact reachable allocation/mapping graph, including shared components and backing independent of a destructible parent. Inventory every access producer against the same scope. Reject incomplete enumeration before granting a release authorization.
2. Close publication and retain the seal across the transaction. Drain work and establish complete local cessation plus fresh translation completion, or qualified permanent local isolation. Do not infer this from software status.
3. Independently exclude the complete requester set and establish relevant host-memory DMA cessation. Intel VT-d rev 3.1 §6.5.4 drain is restricted to the described remapped/system-memory traffic already queued in the root complex; peer traffic and ATS/device translation require separate coverage. The Linux QI wait and capability checks are a candidate boundary, not a qualified lifetime or timeout contract.
4. Meet mandatory MMU notifier postconditions: secondary access must have ceased before return. Retaining a page is not itself cessation. If the actual callback cannot deliver that condition on failure, the mandatory path remains unsolved; do not claim safe release or use an unconditional wait as a bounded solution.
5. Release actual DMA mappings, backing and identifiers only under a closed, same-generation receipt, in dependency order. No release on incomplete or stale proof. Terminal isolation covers the entire remaining declared device; it cannot authorize live reconstitution.
6. Reconstitute separately under a fresh generation with new lifetime cookies, complete independent backing, and fresh admission evidence. No inherited readiness.

The software model implements the transaction's closed-component receipt and reconstitution rules. It does not authenticate or acquire any physical premise. HMM page escrow, HWS refusal, software writer seals, and the existing host DMA isolation candidate are partial native ingredients, not a completed physical transaction. Current G0 still requires the exact donor and build; G1 still requires actual incident artifacts. The actual target topology and rail/requester coverage remain unmeasured. No runtime invocation, installation, reset or physical test is authorized by this document.

References: https://github.com/torvalds/linux/blob/v7.3/drivers/gpu/drm/amd/amdgpu/vi.c ; https://docs.kernel.org/mm/hmm.html ; https://docs.kernel.org/power/pci.html ; Intel VT-d architecture specification rev 3.1 (June 2019), §6.5.4.

## Native ownership checkpoint

The HMM escrow now owns the actual mapped SG table and a device reference for the excluded physical USERPTR lane. This is narrower than IOVA ownership: iommu_deinit_device frees the last device's domains and clears the device IOMMU state regardless of outstanding device/group object references. TTM's mandatory clear_dma_mappings removes LRU entries and calls void unpopulate; neither that caller nor the allocator manager's fini can be inferred safe from retaining an SG. The G2 host block now excludes direct-mapping requirements and conflicting release domains. Remaining transaction must establish physical cessation before irreversible generic parent teardown, or introduce a reviewed domain and allocator lifetime contract at those owners. No generic teardown success is certified.

The new SG ownership candidate requires serialization of publication with mandatory parent teardown. In particular ttm_device_clear_lru_dma_mappings obtains a BO reference under LRU lock, removes the resource from LRU, drops the LRU lock, and calls ttm_tt_unpopulate without taking the BO reservation in that function. Existing reservation-serialized map publication and the candidate's published bit cannot be treated as a complete parent exclusion proof. Parent closure must be established before this path begins; no deployment or qualified notifier return follows from this patch.


### Parent publication join, scoped native candidate

The VI KFD allocation/map/import target entries now use existing DRM unplug SRCU, spanning synchronous operation and unwind. This joins those entries to the original PCI remove's drm_dev_unplug before unload. Peer source lifetime and all asynchronous/internal/non-KFD producers and non-unplug teardown still need explicit ownership/exclusion. It does not qualify an unbounded wait or physical access cessation. See gfx803-kfd-parent-unplug-publication-candidate.patch.

Outer caller edge: kfd_chardev.c::{kfd_ioctl_alloc_memory_of_gpu,kfd_ioctl_import_dmabuf} installs IDR handles after the protected lower call; kfd_ioctl_map_memory_to_gpu performs final sync and per-target TLB flush outside it, and create_queue/acquire_vm are distinct publication sites. These must be included in the eventual whole-parent transaction; a local wrapper or global SRCU grace period alone does not cover them. Existing direct userspace doorbells and asynchronous GPU jobs also require independent hardware retirement. CPU-only control-flow fixture 24/24, no native acceptance.

Outer VM acquisition, queue creation, allocation/import handle installation, and single-local-VI map through final sync/TLB flush are now covered by the same scoped candidate. This supersedes the earlier note that these selected outer operations were wholly outside the gate. Cross-device/import exporter, update-queue, mmap doorbells, asynchronous writers and mandatory parent teardown remain unqualified. The original void flush is not a fresh physical completion receipt.


### Max-cut completion: mandatory lifetime domination, not an additional gate

The minimum ownership obligation is uninterrupted validity of the exact allocation, DMA mapping, domain, allocator and identifier chain through qualified physical cessation and actual release. Independence from the destructible parent is needed wherever that parent can otherwise be destroyed first; an independently allocated parallel manager is not intrinsically required if every destructive entry is demonstrably dominated by cessation and release. Neither route currently closes the mandatory failure path. Choose the existing-parent ordering route first when supported by the original owner; do not transplant generic IOMMU or TTM ownership merely to satisfy an abstract ledger.

| Existing obligation | Native closure and acceptance boundary |
|---|---|
| Whole-parent exclusion | Close the full registered IP and software producer inventory, including deferred work, direct userspace publication, imports/peers, and reset/suspend/remove. Validate native synchronization, unwind and bounded progress. The current outer map restriction is keyed to the source VI requester; it is not proof of every mapping targeting VI from a non-VI source. |
| IOVA/domain lifetime | Prove actual DMA unmap and outstanding-transaction retirement precede irreversible domain/IOVA destruction, or provide an owner-supported lifetime extension through those events. Device, group, and SG object references alone do not establish this. |
| GTT/VRAM/PT lifetime | Prove exact backing/translation and identifier ownership survives until the last physical accessor retires, including mandatory TTM and IP teardown; release in the original owner dependency order. |
| Positive ASIC cessation | Bind completion evidence to the actual registered engine/requester and current generation. Neither an idle-looking register, software fence, reset return, SRCU grace period nor host-only blocking is sufficient for the complete local and host scope. |
| Mandatory notifier | Prove the original secondary-access update before returning success, under both normal and mandatory failure circumstances. Nonblockable retry does not discharge a later blockable or release callback. Page retention is not an alternative to the required access exclusion. |

The separately excluded VI USERPTR refusal control already exists; it may reduce the diagnostic workload but is not a repair of previously published mappings or other access paths. Do not promote it to the normal profile as a completion shortcut. The existing parent-unplug candidate is likewise scoped to the selected entries, not a generic parent lifetime proof.

External API contracts: Linux HMM https://docs.kernel.org/mm/hmm.html ; DRM unplug https://docs.kernel.org/7.2/gpu/drm-internals.html ; PCI driver teardown https://docs.kernel.org/7.0/PCI/pci.html ; PCI error recovery https://docs.kernel.org/PCI/pci-error-recovery.html . These specify required behavior and recovery interfaces, not positive Polaris-specific cessation evidence.

This checkpoint is a source/specification audit only. No native code, qualification status, physical receipt, or readmission is changed. G0 remains unexecuted without the exact donors; G2/G3 and G4 native acceptance remain open.


### Earliest destructive boundary and native shutdown disposition

Exact original Linux v7.3 source: amdgpu_drv.c::amdgpu_pci_remove calls drm_dev_unplug, then amdgpu_driver_unload_kms, then pci_disable_device and an unchecked pci_wait_for_pending_transaction. amdgpu_kms.c::amdgpu_driver_unload_kms calls amdgpu_device_fini_hw. That path calls amdgpu_fence_driver_hw_fini (forced completion on unplug or failed wait), KFD teardown via early IP fini, then TTM clear_dma_mappings and GART dummy page fini. IP hw_fini errors were discarded by a void wrapper and status.hw cleared. kgd2kfd_suspend discarded each DQM stop result; kgd2kfd_teardown_processes has an unbounded process-count wait. pci_disable_device is enable-counted; its return does not prove bus mastering stopped. The later PCI pending bit cannot retroactively certify the earlier releases.

The original-owner route therefore requires physical cessation before the earliest destructive consumer, including forced fence completion if it permits resource release, not only before TTM or IOMMU fini. A pre-destructive quiescence phase must retain the original owners and all applicable completion evidence. Do not simply reorder PCI disable ahead of hardware-specific shutdown, which may need functioning DMA and MMIO. Do not return early from mandatory void remove as if it canceled generic teardown.

Isolated native RFC gfx803-native-parent-fini-status-candidate.patch (commit 3545e40cbcdffe628c700a4fa47d3210a67cd7b1; blob 7ff671c88d07e13c88e818c3a5159567e974c6c5) returns first ordinary KFD queue-stop error across all nodes, propagates the bridge result, joins early/IP/SMU/userq statuses at the parent, and reports the late failed PCI pending check. Preserves existing cleanup and status.hw disposition; no new release authorization. Ordinary reset/suspend callers still discard the new return; S0ix retains its original halt semantics. This is deliberately outside both qualification profiles until full contextual composition and native build. Exact standalone source replay of 10 hunks across 5 v7.3 files passed; no full profile replay. Local C fixture with exact two changed KFD wrapper bodies and stubbed callbacks passed 112/112 scenarios, including combinations of three node errors, initialized/uninitialized, process suspend, S0ix, and no KFD. Fixture scripts/gfx803_native_parent_fini_mock.c committed at ca7440b83ccac421101bb65040a697e85e21bce8; locally compiled fixture SHA-256 e1a37dca49c3f5a037fe3b7f98264825fddb176a19947431cb6e643a36cc097f. Parent device/IP code not compiled; no lockdep, native concurrency, physical receipt, deployment or readmission.

Original source anchors: https://github.com/torvalds/linux/blob/v7.3/drivers/gpu/drm/amd/amdgpu/amdgpu_drv.c#L2555 ; https://github.com/torvalds/linux/blob/v7.3/drivers/gpu/drm/amd/amdgpu/amdgpu_device.c#L4273 ; https://github.com/torvalds/linux/blob/v7.3/drivers/gpu/drm/amd/amdgpu/amdgpu_fence.c#L533 ; https://github.com/torvalds/linux/blob/v7.3/drivers/gpu/drm/amd/amdkfd/kfd_device.c#L1081 ; https://github.com/torvalds/linux/blob/v7.3/drivers/pci/pci.c#L2236 .


## Phase A+C integrated delivery checkpoint — 10 December 2026

### A: current source and build acceptance

The prior operator-reported donor is /var/tmp/linux_v73_donor/cachyos-7.3.0-2 (docs/receipts/gfx803_drm_operator_native_build_20261208.json). That report covers the old 14-patch DRM profile and is not today's acceptance. Neither that directory nor the reported operator repository mount is available in this container; /usr/src contains Debian 6.12 headers and no complete Linux/ROCr donor. DNS for github.com/raw.githubusercontent.com unavailable in the local container; raw joined-patch URL through web also inaccessible. Connector retrieval supports original reference-source inspection, not full deployed-donor acquisition. gcc/clang/make/cmake present; bc/flex/bison absent from PATH. No wrong-donor kernel build, installation, CI or GPU invocation.

Extend the existing stage/build owners (701eda06, 02d2174a, 332c05a1, 71f7a07f). Full-tree staging records deterministic relative path/type/mode/file content identities and relocatable symlink targets, excluding .git and the generated root stage receipt during verification. Reject external or absolute source links, unsupported special entries, reserved donor receipt path, observed copy/source drift. Independently match original snapshot to copied tree, then hash patched output and recheck original; both build profiles verify the full staged tree at object acceptance, joined Linux after linking and ROCr after build, DRM link continuation checks prior full-tree evidence and current tree. Verify copied kernel config against recorded input before olddefconfig. This adds full-tree scans and requires Python with hashlib.file_digest; not a filesystem-atomic snapshot, full toolchain/deployed-binary attestation or assurance about external toolchain files. Existing older object-build receipts intentionally cannot pass the new DRM link continuation; they remain historical evidence.

Executed exact checked-in module blob 596e565c8462b9ab57219f3d9e2dc55c603f1489 and exact new test blobs 5fcab4169cebdb2226a3138b3ea0d7bf05617b41 (full-tree controls) and 29b070b10babb71ce88c3c9bea6095b3ae663d4f (joined patch controls) locally using 90 s bound. 14/14 Python test methods passed in 0.135 s, including 12 full-tree fixture controls, actual git apply on synthetic joined-patch preimages (10 hunks, 5 files), and compiled exact two-wrapper fixture (112 scenarios within one test; not 112 additional test methods). Native kernel parent code, full repository suite and full donor builds not executed.

### C: reconcile the existing owner before attempting phase separation

The standalone parent-fini patch conflicted with gfx803-parent-retirement-userptr-publication-rfc.patch: original kgd2kfd_suspend already latches KFD GTT uncertainty for each failed queue stop. Keep that call on every failure and independently retain first errno in the joined wrapper. All 28 preceding joined Linux patch contents were inspected for hunks touching the five target files; 10 have relevant sections, comprising 30 exact-context preceding hunks. Replayed those hunks in manifest order against original v7.3 blobs, then all 10 new hunks matched. Final normalized joined patch blob ede9bfee600d2ab8d1b1add302f7e346089385e9 is locally verified and exact synthetic git apply agrees with the independent stage helper. Existing standalone source/control retained; joined form now appended only to excluded qualification profile (16 base + 13 excluded; separate DRM 31 unchanged; commit f666e5538185f0a29fc6665bbf4e72f86d9e5103). Full current-profile replay and actual donor compilation remain open. No error propagation loss relative to covered GTT latch. S0ix original halt semantics retained; ordinary reset/suspend callers still require disposition and legal rollback review. This is a partial native integration, not C2 completion.

### Complete registered-IP callback inventory: why a parent-loop move does not work

Original Linux v7.3 vi_set_ip_blocks for Polaris10/11/12/VEGAM registers VI common, GMC8.1, Tonga IH, GFX8, SDMA3.1, PP SMU, optional VKMS or DC, UVD6.3, VCE3.4. The following is a source callback inventory, not a live runtime/active object census. The table marks real side effects that must be separated or retained by C1/C2/C4; it is not positive cessation evidence.

| Original owner | Verified shutdown effect | Native separation requirement |
|---|---|---|
| VI common (vi_common_hw_fini) | Disables doorbell aperture at existing finalizer | Close all direct and software publication before first release, not assume the late aperture call handles issued work |
| GMC8.1 (gmc_v8_0_gart_disable / sw_fini) | HW finalizer disables contexts/TLB/cache by register writes; SW finalizer force releases GEM, VM manager, GART table/BO and firmware | Fresh translation/physical acknowledgement while backing remains owned; no authority from disable issuance |
| Tonga IH (tonga_ih_irq_disable / sw_fini) | Interrupt disable and fixed delay; later IRQ software/domain destruction | Preserve completion observation until all writers retired; cover ring/writeback and deferred handlers separately |
| GFX8 (gfx_v8_0_hw_fini) | KCQ disable, CP/RLC idle handling, stop issuance; earlier leaf RFC preserves errors | Actual engine completion including direct and KIQ/HQD paths and truthful fence provenance; IRQ disable or fini status not a receipt |
| KFD (stop_cpsch / unmap_queues_cpsch) | Original stop unmaps, releases packet IB/fence GTT and other allocations; even successful unmap in integrated base calls pm_release_ib | Split at the actual DQM/packet-manager owner before first release, not only around the high-level suspend wrapper; retain exact runlist/query/queue backing |
| SDMA3.1 (sdma_v3_0_enable / gfx_stop) | Disables context switching, ring/IB and issues per-instance halt; no checked positive completion in hw_fini | Stop all instances and migration/direct/KFD writers with scoped proof before PT/BO release |
| PP SMU (pp_hw_fini) | Cancels thermal delayed work and calls hwmgr_hw_fini | Audit power/firmware side effects and dependencies before moving; no rail-domain receipt |
| DC (dm_hw_fini / amdgpu_dm_fini) | Releases devres group, destroys workqueues and display objects; conditionally frees DMUB/CRC BOs | Separate actual scanout/worker quiescence and applicable firmware/BO access from destruction; existing hw_fini is destructive |
| VKMS (amdgpu_vkms_hw_fini / sw_fini) | HW callback no-op; SW callback tears down polling/mode config and frees EDID/output | Select actual configured variant; no positive access proof from no-op |
| UVD6.3 (uvd_v6_0_stop / sw_fini) | Cancels idle worker, existing stop sequence, writes status clear; later suspends and frees rings | Actual firmware/access cessation independent of software-cleared status |
| VCE3.4 (vce_v3_0_hw_fini / stop) | Cancels idle worker, checks idle, issues stop/reset and clockgating; later SW suspension/free | Scope to active instances and firmware transactions; idle/return alone not full physical proof |

Exact source blobs: vi.c e926d09128e0b0d92ea3c4b8ec2d2188c23f9456; gmc_v8_0.c 64ebedc595b5005bd32963d3d9513b27e1031849; tonga_ih.c a3e883f6f099225361d511889cecef75d551e06e; gfx_v8_0.c 7f91186ef1d1e16135e2fe004f874cdda9d4e911; sdma_v3_0.c c390767c9088935dc6f4e722e008138b918f75dc; amd_powerplay.c 7c70e228a5bae9ade48731a1681c4503bf21c1ec; amdgpu_dm.c 47a0ff2ed03592c4314a22dc5e3618d37adfd09b; amdgpu_vkms.c c835504fdf2b00c40fe59e01b57c51dc926961c9; uvd_v6_0.c bbd0e05d39e51003ab394be989352410a70b483c; vce_v3_0.c 4dbbeaf97ad19be0dd843b7f8306a5fb5989a29e; kfd_device_queue_manager.c 4594824985e1eff3cb1cde0726553b25ad1bab3e. Repository torvalds/linux ref v7.3; source findings, not deployed binary equivalence.

**C3 mechanism decision, conditional:** existing HWS/queue/fence/TLB mechanisms are local candidate ingredients, not proven complete access cessation; VT-d candidate is restricted host-domain isolation and cannot prove VRAM/GART/peer/local writer retirement; checked BACO is software transition disposition not independently measured complete rail coverage; qualified terminal-only platform isolation remains a possible route if actual scope and host drain can be established. No currently supported positive whole-device witness has been established for the target. Do not move destructive hw_fini callbacks earlier, treat reset success as proof, introduce unqualified hardware commands, or add another release consumer before closing C1-C4 together. Mandatory notifier and parent failure path are still open. Next integrated work: separate actual KFD packet/queue and display/fence leaf ownership from release, bind complete producer inventory and positive mechanism contract, implement original-owner release/MMU consumer only once its premises exist. If platform cannot support a mode, report it unsupported rather than claim a safe transaction.



### Phase A+C: native HWS query/release separation checkpoint

A1/A3 rechecked in the local container: /var/tmp/linux_v73_donor/cachyos-7.3.0-2 is absent; /usr/src contains 6.12 headers, not the complete target donor. git ls-remote https://github.com/torvalds/linux.git refs/tags/v7.3 failed with "Could not resolve host: github.com"; bc/flex/bison absent from PATH. No native target build can be claimed here. Continue exact reference/patch source work via the existing connector; no substitute kernel compile or CI.

C2: exact existing HWS scope candidate gfx803-hws-physical-retirement-scope-candidate.patch (blob 35fc3ad519e6cdd791b0ca05aa601fea602bb866) postimage combines fresh query sequence, unmap, preemption/SDMA checks and retirement sequence update with pm_release_ib and active_runlist=false. The original halt_cpsch also invokes this release-producing unmap path. Extract unmap_queues_cpsch_prepare_locked from that exact postimage; keep existing guard and reset-domain acquisition in the legacy wrapper, its release and active_runlist update on success, unlock on every acquired path, existing error and hang handling. No new independent invocation, no physical authority, no change to the active or compile qualification manifests. KFD GC version is treated as the original configured device property; no concurrent hardware behavior is established by the fixture.

Candidate patches/linux/gfx803-hws-query-release-separation-candidate.patch (27f19a6f86162855898e4b275f52d438618f8206, blob 25423145900e19c52bfd5343f9701d7c6e2ea97a) derived from the exact HWS scope patch postimage; all eight subsequent joined patch files inspected, none modifies this unmap definition. A selective original-source replay attempt did not reproduce the full HWS preimage because other preceding hunks were omitted; do not report full stacked replay. Reconstructed exact candidate bytes locally and verified git hash-object equals the committed blob. Real git apply --check and git apply on synthetic preimage passed, output matched exact postimage. Extracted original and both new C bodies, compiled with cc -std=c11 -O2 -Wall -Wextra -Werror; 147456/147456 exhaustive bounded stub combinations matched return status, callback and lock trace, query/retired counters, fence word, active_runlist, hang and uncertainty state (one test, not 147456 native kernel tests). Committed reproducible test tests/test_gfx803_hws_query_release_separation.py at 84fd8f011ab697f7656ca8dc6cabcea368087cdb. Equivalent local extraction and C harness executed; repository test wrapper itself not separately executed in a full checkout.

The extracted preparation is a structural boundary only, not a certified non-destructive transaction. It still performs existing query/hang handling; a future caller would need to retain DQM/reset and whole-parent publication exclusion across the actual release decision, retain packet/queue backing, distinguish retired query metadata from release authority and prevent restart/republication. In particular pm_release_ib clears pm->allocated after kfd_gtt_sa_free; a GTT retention list does not preserve complete packet-manager ownership, and device_queue_manager_uninit still invokes stop, uninitialize and destroys DQM. Existing stop_cpsch additionally frees fence backing and uninitializes packet manager after unmap. These are C2/C4 consumers, not solved by the extraction.

Other original leaf boundaries verified:
- amdgpu_fence_wait_empty captures sync_seq tail and returns zero if no tail fence/ref; dma_fence_wait(fence,false) is not bounded by a deadline and its return does not certify successful execution. amdgpu_fence_driver_hw_fini may force error completion then delete fallback timer, and sw_fini removes scheduler/fence ownership. Do not repurpose this function as an all-writer physical proof; a non-destructive phase needs full inventory and preserved observation.
- dm_suspend is not a drop-in remove quiescence path: reset branch copies cached DC state, toggles interrupts, commits zero streams and keeps dc_lock held on success for the reset/resume protocol; normal suspend has separate state/cache/power operations. dm_hw_fini releases devres, and dm_fini destroys display ownership. Need scoped scanout/worker/firmware proof and explicit ownership across the real atomic commit rather than move either entire callback.

Next C cut remains integrated C1-C4: independent complete physical cessation and whole-parent exclusion, owner-preserving KFD packet/queue and display/fence preparation, followed by mandatory release/MMU consumer only under actual qualified premises. No qualified local/host physical witness, complete native lifecycle or deployment authorization follows from this checkpoint.


### Phase A+C: complete joined reference composition and coupled leaf boundaries

A2 reference composition: exact unique-context replay of every affected source file in the 29-patch joined profile plus the HWS query/release refactor, using original torvalds/linux:v7.3 Git blobs and manifest order, completed across disjoint file groups. 304/304 hunks over 35/35 patched files; no failures. An oversized connector batch exceeded its tool-call limit; subsequent complete disjoint batches replaced it. The separate DRM profile and ROCr were not replayed in this checkpoint. The HWS refactor is now in the **excluded compile-only** profile (16 base + 14 qualification patches; 31 DRM unchanged), manifest commit ca776286ca33876a4ea3392b5448a5fedbf12afa. Full reference receipt: docs/receipts/gfx803_joined_reference_replay_20261210.json (b8274190dddafe5feadd53ffbbd4f759651db27c). Reference replay is not actual deployed donor git apply, native compilation, KUnit, lockdep, or physical acceptance. No new runtime release authority. A1/A3 checked directly: historical target donor directory absent, only Linux 6.12 headers under /usr/src; git ls-remote github.com failed DNS; cc/git present, bc/flex/bison absent from PATH.

C2 coupled KFD/fence structural candidate patches/linux/gfx803-native-leaf-cleanup-boundaries-candidate.patch (commit 0d7a6f6886e9b287a733dbfbd8701ab32f5f72c9, exact blob f0372e97e927bbad8926872f7cd4097fb1ffe54f). Extract existing stop_cpsch_release_scheduler_locked from exact joined DQM postimage; keep original uncertainty guard, DQM lock and ordering. Extract amdgpu_fence_ring_hw_fini_legacy from original fence driver; retain per-ring original wait, force completion, IRQ-put and timer-delete ordering. No new independent caller, no bounded wait or positive physical receipt, no change to mandatory failure behavior. HWS legacy unmap still releases IB before scheduler cleanup. Candidate is outside both qualification profiles; its two exact extracted preimages were used to construct a local synthetic patch application fixture. Local git apply --check and git apply passed and exact postimages matched. Locally compiled exact old/new bodies with cc -std=c11 -O2 -Wall -Wextra -Werror -pedantic and checked callback trace, lock state, return value, scheduler and uncertainty dispositions. 48/48 KFD and 21504/21504 fence combinations passed, including modelled unplug changes between calls. Reproducible scripts/gfx803_native_leaf_cleanup_mock.py (commit 96cd1b38940706e3c7126e499c5abd44965be5c9, exact local and remote blob 9301d6a3d2dc7c49f317349393a9f875bf7a52f7) rerun under 90 s bound successfully. No native kernel build or actual concurrent/hardware acceptance.

C1/C2/C4: **earlier display BO release boundary** is not only dm_hw_fini. Original amdgpu_device_fini_hw calls drm_atomic_helper_shutdown before fence HW fini and IP finalization. drm_atomic_helper_shutdown calls drm_atomic_helper_disable_all; the latter sets inactive CRTCs, disconnects plane/framebuffer state and calls drm_atomic_commit. The AMDGPU DM commit tail calls drm_atomic_helper_commit_hw_done; conditional drm_atomic_helper_wait_for_flip_done; drm_atomic_helper_cleanup_planes. The original flip helper returns void, logs timeout and continues (and completes fake_commit if present). Cleanup dispatches the old plane's cleanup_fb callback; amdgpu_dm_plane_helper_cleanup_fb reserves the old BO, unpins it, unreserves it and drops its BO reference. Thus moving dm_hw_fini or checking atomic commit return cannot establish continuous backing ownership across this earlier release. Source files: drm_atomic_helper.c 285aac3554dfd64afb63c0d8fad902788305af12; amdgpu_dm.c 47a0ff2ed03592c4314a22dc5e3618d37adfd09b; amdgpu_dm_plane.c a2b8f70336160f724327195b4f44863dee3422d4 (original v7.3). A framebuffer reference alone is not an independent BO pin. The physical transaction must preserve actual old scanout backing before commit, through the real scanout completion/terminal-isolation boundary and cleanup; enumerate active planes, cursor and shared/exported BOs, actual pin lifetimes, concurrent commits and firmware/worker access. No display code changed: no qualified scanout cessation producer or safe ownership-extension contract has been established. This supersedes treating only DM finalizer cleanup as the earliest display release.

C3 remains the controlling blocker: a defensible actual ASIC/local-access and independent host/DMA cessation mechanism is needed before changing mandatory release consumers. Structural extraction deliberately does not change release policy. Complete the original-owner lifetime and mandatory MMU semantics with supported physical producers; do not continue producing standalone mechanical extracts as a substitute for physical closure. No deployment, GPU execution, installation, reset or admission change.


## C3 mechanism selection and native MMU weld — 10 December 2026

This is a source-grounded mechanism decision and consumer contract, not a new physical receipt or native implementation. Retain the 30-patch excluded joined profile and its reference replay receipt. No new hardware operations, no promotion of the isolated leaf cleanup patch.

### Native mechanism selection

Original Linux v7.3 vi_asic_reset_method chooses LEGACY (PCI config reset) or BACO on Polaris according to native support, with explicit overrides. vi_asic_pci_config_reset clears bus mastering, calls void amdgpu_device_pci_config_reset (unchecked config write), then uses readable CONFIG_MEMSIZE as readiness and re-enables bus mastering. It is recovery, not persistent isolation or an authenticated old-access drain. amdgpu_dpm_baco_reset enters then exits BACO under the PM mutex. Existing amdgpu_dpm_baco_enter and amdgpu_dpm_baco_exit separately exist; each takes and releases the PM mutex within the call. Thus neither entry return nor completed reset holds an isolation epoch across subsequent owner release. Reuse native entry/exit owners if qualified; do not introduce new sequences or call them from a notifier without a legal context and lock-order proof.

Polaris BACO original entry has framebuffer-request rejection, clock, isolation and power-off stages and mode waits. Existing excluded checked-transition patch preserves errors but does not establish independent scope, actual rail cessation or bounded successful completion. The SMU7 capability path tests platform capability and a BIF strap; this is advertised support, not an independent power observation. The 2020 XDC BACO design presentation describes a live bus interface, config-cycle wake and doorbell-triggered exit coordination. This is prior art, not proof that every described wake behavior applies to this specific Polaris board. Qualification must establish actual wake paths and keep the isolation valid continuously through release; post-entry config/MMIO observations may themselves invalidate the premise on relevant hardware. The native DPM support check excludes S3 due to observed failures and notes companion-device power effects. Do not equate loss of VRAM, unreadable config, a reset-success bit or the old faulted run with actual physical cessation.

GMC8 direct VMID flush writes VM_INVALIDATE_REQUEST with no completion observation. The PASID path forms a VMID mask, writes request and reads VM_INVALIDATE_RESPONSE once without a checked result; ring emission writes request without a response wait. A register read/ordered write alone is not a fresh scoped completion proof. Original gmc_v8_0_wait_for_idle tests MCB (including non-display), MCC, MCD, VMC and VMC1; gmc_v8_0_is_idle omits VMC1. Even the wider idle poll is an observation of selected busy bits, not producer exclusion or a documented all-access drain. Existing HWS fresh query retains narrower firmware-specific evidence; do not upgrade either to a whole-device receipt.

For an independent terminal path, original amdgpu_device_supports_boco requires CONFIG_HOTPLUG_PCI_PCIE and either has_pr3 or the stated hybrid-ATPX route. This identifies a possible platform-controlled power-removal mechanism, not actual target support or proven removal of every board supply. Linux PCI PM documentation distinguishes true D3cold main-power removal from programmable D3hot. Original pci_update_current_state can assign cached PCI_D3cold on an unsuccessful PMCSR/config read. Hence cached D3cold and d3cold_allowed are explicitly not evidence of actual rail removal. Need platform/board authority covering slot and auxiliary supplies, relevant companion/peer functions and wake exclusion; independently prove already-issued host transactions complete. Existing read-only scripts/gfx803_pci_topology_preflight.py is only candidate topology, never power or DMA proof. No actual target BOCO or independently controlled slot-power capability established.

| Candidate | Qualified fact available now | Required positive producer before use | Consumer scope |
|---|---|---|---|
| HWS fresh unmap/query | Scoped source-level queue retirement candidate | Actual generation-bound all relevant queue/HIQ/SDMA accesses complete; no republish; separate other writer/translation scope | KFD runlist and queue backing only within complete accessor closure |
| GFX/SDMA/GMC/IH/display/media | Native per-IP stop and selected idle/readback contracts | Actual registered instance inventory, no publication, supported completion semantics for all relevant accesses and translations | Live local BO/PT/fence/scanout ownership; no independent host isolation from local status |
| BACO held isolation | Existing native entry/exit and checked transition candidate | Fresh verified local isolation and all relevant power/firmware domains, continuous wake exclusion, original owner survival | Terminal local backing scope only after qualified independent host/peer coverage; no current live reconstruction authority |
| BOCO/true platform power removal | Conditional native platform eligibility predicate | Actual independent power isolation including auxiliary supplies/companions and continuous no-wake interval | Terminal local scope if supported; no proof of previously queued host transactions |
| Legacy config reset | Existing recovery operation | Stronger independent old-access cessation and no republication required; current operation re-enables master | Recovery sequencing only; not a standalone release witness |
| VT-d block/drain | Restricted legacy strict translated singleton candidate | Actual requester/alias/P2P/ATS scope, checked bounded host drain and domain lifetime; no reattach | Covered system-memory DMA scope only, not VRAM, display, local PT, peer or notifier success alone |

### Coupled order and mandatory failure condition

For each actual access edge e=(writer, backing), close publication and prove either (i) its already-issued accesses and translations have retired, or (ii) a qualified isolation mechanism continuously prevents those accesses for the remaining lifetime of the old generation. For system-memory edges, independently cover already-issued host requests, including those beyond the device, before host backing reuse. For a mixed scope use the union of all relevant edges, not the intersection of one convenient mechanism's coverage. Retain the exact original backing/IOVA/pin/identifier owner until its last edge is closed and the release consumer completes.

Do not blindly combine the existing pre-unload terminal VT-d attempt with live GPU/HWS quiescence: the latter may need functioning DMA to produce its query or complete firmware operations. The terminal path must not depend for its proof on successful GPU queries after the necessary access path has been blocked. Host block, local isolation, and host drain must be arranged according to the actual supported mechanism and owner ordering; no assumed commutation. In particular do not issue a config read after BACO entry as if it could not wake the device. Terminal hardware isolation and actual generic driver cleanup must also be compatible: the existing cleanup uses hardware access, and an inaccessible ASIC cannot be assumed to tolerate it. No current implementation of this ordering is qualified.

Mandatory failure lemma (conditional): if a published mapping can reach a state where all admitted cessation mechanisms can fail to produce a complete receipt, and the mandatory callback has no legal retry/failure path in that state, bounded correct callback completion is not established. Returning success violates the cessation premise; returning failure does not meet the API; indefinite retention/wait does not establish bounded completion. This is not a hardware impossibility theorem: it identifies the missing premise. A supported fallback for every admitted failure state must be established before exposing such mappings, or exposure restricted as a separately stated capability limitation (not equivalent to repairing the original workload).

### Native MMU two-pass weld (existing core API, not a parallel notifier)

The exact v7.3 include/linux/mmu_notifier.h already has mmu_interval_notifier_ops.invalidate_start and invalidate_finish. mm/mmu_notifier.c::mn_itree_invalidate collects finish objects from successful starts and calls mn_itree_finish_pass before returning, including the finish objects already collected when a later nonblockable start returns false. A blockable false emits WARN_ON and continues; it does not provide a failure escape. mn_itree_release uses a blockable full-range release and calls finish before mn_itree_inv_end; false warns. Finish is void. If no finish object is returned, start must satisfy the whole invalidation itself. This is a legitimate native split between beginning cessation and consuming completion, not deferred asynchronous success or an escape from mandatory progress.

Prior art: Thomas Hellström, 5 March 2026, v4 two-pass MMU interval notifier (https://lkml.iu.edu/2603.0/08388.html) and Xe userptr conversion (https://lkml.iu.edu/2603.0/08391.html). The Xe design starts multiple GPU operations before waiting, protects its embedded finish record against concurrent use and falls back synchronously. Reuse the native API concept, not its assumption that an unbounded fence wait/error warning supplies physical cessation. A per-invocation finish record or supported serialization is needed; no allocation-dependent mandatory escape or lock held across callbacks that conflicts with another start.

Consumer binding for current AMDGPU/KFD owners:
- GFX HMM amdgpu_hmm_invalidate_gfx currently sets sequence/invalidation under notifier_lock and waits reservation fences with MAX_SCHEDULE_TIMEOUT; logs failure and returns true. The two-pass candidate shape must retain the affected BO and exact owner in start, close new secondary publication and initiate supported scoped retirement; finish must actually establish required secondary-access cessation before returning, preserve dirty/access accounting and retain backing until legal release.
- HSA amdgpu_hmm_invalidate_hsa invokes evict_userptr and returns true. Join actual KFD queue retirement, mapping scope and original HMM/SG backing; no success based on an eviction count or void callback.
- SVM svm_range_cpu_invalidate_pagetables returns true immediately on MMU_NOTIFY_RELEASE in the original donor. Prove the separate process-release ordering dominates actual secondary access; do not infer it from the return. For ordinary range invalidation and unmap preserve the real range/GPU set and all cross-device users through native start/finish. No unsupported lock transfer between phases.
- TTM mandatory unpopulate, GPUVM/PASID/IOVA removal, KFD packet/fence ownership, display old-plane cleanup and native parent destruction remain release consumers after the applicable cut. Notifier completion is a distinct event from actual backing free; both must be ordered after the required physical cessation. The existing assembly model requires supplied physical witness roles, not actual hardware authentication. Do not mint those witnesses from the above source or topology evidence.

### Exact inspected source identities and external references

torvalds/linux:v7.3: vi.c e926d09128e0b0d92ea3c4b8ec2d2188c23f9456; amdgpu_device.c 9269e780feb730d881697b0663318718c777d98a; gmc_v8_0.c 64ebedc595b5005bd32963d3d9513b27e1031849; drivers/gpu/drm/amd/pm/amdgpu_dpm.c 808be6c425bff5142646427b7451bf933ef172a8; smu7_baco.c ad60918aaae1ce1708ae42fd5bb457bcb6c93c99; polaris_baco.c a6a6d43b09f8f615bdbb1b189c04ac0ce0416d60; drivers/pci/pci.c d79d2ee4ac69b325ab0b05aab5d0fc4d18b5e410; include/linux/mmu_notifier.h a11a44eef521e979ecf1716b63fa8af217a0f9d0; mm/mmu_notifier.c df69ba6e797f76ff4e399ba7283f6c1e20ccf6ca; amdgpu_hmm.c a7d13e337d8468796537f7ee68c4d41d7724cf1b; kfd_svm.c d7f2ff5c8f024ad71c1fd9b6d074fb548ae078ab.
External: https://docs.kernel.org/power/pci.html ; https://docs.kernel.org/PCI/pci-error-recovery.html ; XDC 2020 BACO design description https://lpc.events/event/9/timetable/?print=1&view=standard (BACO session, wake/doorbell considerations); Hellström prior art above. No public target-specific complete rail/access/drain contract found in this review; no live target observations. Source review only, no new native patch, build, hardware test, release or admission.

**C3 decision:** retain live scoped retirement as the normal path; investigate held BACO versus genuinely independent platform power removal as the terminal local path, joined to independent host/peer closure. Neither yet supplies a supported total fallback for mandatory MMU paths. The existing core two-pass notifier is the selected potential integration seam, conditional on the positive producers and native lifetime/lock contracts. C3/C4 remain open; do not count source mechanism selection as physical closure.


### C3 follow-up: separate host capability, local cessation and mandatory completion

Target-class evidence: Intel advertises VT-d for the i7-7700K (https://www.intel.com/content/www/us/en/products/sku/97129/intel-core-i77700k-processor-8m-cache-up-to-4-50-ghz/specifications.html). That is CPU product capability, not proof that this board firmware enables remapping, the GPU is attached to a suitable unit, or the required drain bits are set. Linux PCIe D3cold development explicitly discusses the usual absence of direct ACPI _PR3 control for plug-in cards (https://lkml.iu.edu/1206.2/03537.html). This is not a determination about the particular target motherboard or auxiliary GPU supply.

**Actual passive platform capability producer implemented.** Existing scripts/gfx803_pci_topology_preflight.py now records the cached PCI subsystem/revision and firmware-node identity, links each PCI function to its actual IOMMU sysfs unit and checks the reverse device link. Original drivers/iommu/iommu-sysfs.c establishes those two links. Original Intel iommu.c cap_show/ecap_show return stored iommu->cap/ecap, not a new register read. Exact v7.3 iommu.h masks: CAP RD bit 55, WD bit 54; ECAP QI bit 1, device IOTLB bit 2, PRS bit 29, PASID bit 40, scalable mode bit 43. Parse unsigned 64-bit hex only; missing, malformed and all-ones reads are unknown. Screen the narrow host capability independently from local D3cold policy and companion power coverage; a same-group companion or DMA-FQ remains a blocker for the existing singleton strict DMA candidate. A separately grouped companion is not evidence of complete aliases/peer closure. ECAP support is not active ATS/PASID/PRI/scalable-mode enablement. The original native predicate sm_supported also tests intel_iommu_sm. No config-space, BAR, reset, power-control writes or active GPU probing. Preserve old combined topology field with its original meaning and advance report schema to v2; new host_capability_candidate_only is a screen, not an admission or DMA authority. Every authority flag remains false. No target report acquired in this container.

Source commit 1efdc0c04aaef151b039708a21f2ec8d88f9f66a (blob 7efcc21fdcc793144521fc76fa0ac01f4d7559d1); test commit d9e1a3a8d1e94ec09505f424ae064a3cea749eeb (blob 446117e6d810e778eba83a9a8968b10a8c9db006). Reconstructed exact prior source/test Git blobs locally, implemented and ran timeout 90 python -m unittest discover -s tests -p test_gfx803_pci_topology_preflight.py -v; 17/17 passed in 0.058 s (8 prior, 9 new). Both resulting local Git blobs equal connector-reported committed blobs. Synthetic sysfs only, no native/hardware acceptance. Reference sources: torvalds/linux:v7.3 drivers/iommu/iommu-sysfs.c 937d1c749843fa3c7fb15683cae9ad70b5116dc6; drivers/iommu/intel/iommu.c 2e3b3ab216f8f51d1dcfc7f24755f76ed300a561; iommu.h 23dbe6c24439fe76310d08b64d2f64c7c9db4418; drivers/pci/pci-sysfs.c 1f21856aac8a7dd72bebcf1cb803b66486241cce.

**Live translation path:** exact GFX8 gfx_v8_0_ring_emit_vm_flush and SDMA3 sdma_v3_0_ring_emit_vm_flush both follow the GMC invalidate request with a register wait whose comparison is always, zero reference and mask, rather than a fresh checked response for the requested VMID. GFX adds PFP/ME sync where applicable; SDMA adds its existing hang workaround. This establishes an existing ordered-read sequence; it does NOT establish that the sequence is ineffective, since the target register may serialize completion in hardware. Need authoritative ordering semantics of that read, or a supported fresh acknowledgement producer, before treating it as physical completion. Do not replace the sequence with invented register programming. Exact blobs gfx_v8_0.c 7f91186ef1d1e16135e2fe004f874cdda9d4e911; sdma_v3_0.c c390767c9088935dc6f4e722e008138b918f75dc.

**Bounded independent host route:** original drivers/iommu/intel/dmar.c::qi_submit_sync (blob ba675b08cd2089b99030124e62df620dc9f9f984) returns zero if QI absent, waits without an explicit deadline for queue space and QI_DONE, and retries EAGAIN. Its wait descriptor writes to the physical address of qi->desc_status[wait_index]. Ordinary exit marks slots QI_FREE and reclaims them. Consequently an arbitrary timeout followed by ordinary reclaim can permit a late completion write to a reused status slot. A bounded caller needs an owner-supported pending/uncertain QI submission lifecycle, including reservation, retained completion storage and descriptor slots through acknowledged completion or qualified remapper cessation; no timeout-as-success and no new indefinite IRQ-disabled wait. Also prove attach/context/block and lock-order bounds, not just final wait. Even a bounded failure return cannot discharge a mandatory MMU callback unless an independent complete fallback or legal non-publication restriction exists. No QI implementation change made.

**Consumer projection rather than blanket device scope:** for an actual invalidated host-page range R, the physical memory-safety condition concerns every edge whose target is that range, including queued transactions, requester aliases and alternate peer paths. A qualified independent host block/drain can in principle cover these edges without proving cessation of unrelated local VRAM activity. This is a conditional memory-access result, NOT a completed MMU notifier or authority to release DQM, GART, VRAM, display or the parent. The actual HMM contract also requires the secondary mapping update or stopping use of SPTEs (https://docs.kernel.org/mm/hmm.html; exact notifier header already recorded). An IOMMU block preventing final memory access does not by itself prove that a stale GPU SPTE is no longer used internally, nor that dirty/access accounting, mapping/domain lifetimes or future republication are correct. Require native MMU semantic acceptance for this terminal route, not merely safe host pages. Peer routing may bypass the root complex and even occur internally within a multifunction device (https://docs.kernel.org/driver-api/pci/p2pdma.html); singleton group and an IOMMU block are not proof of complete path coverage. Whole-device release still requires the full closed component and independent local cessation. Preserve the existing assembly full-device acceptance rule; no synthetic witnesses minted.

Next decision boundary: the read-only actual platform report and authoritative board/wake/local completion contract determine eligible mechanisms, then establish bounded remapper operation/ownership and secondary-mapping semantics, then wire the existing native two-pass notifier and backing consumers. No supported total bounded fallback established for all original published mappings. C3 and native C4 remain open. Actual deployed donor still absent locally (6.12 headers only; bc/flex/bison absent), no native build, GPU execution, install or readmission. No patch profile changed in this cut.


### C3 producer checkpoint: QI storage retirement, readback provenance and platform identity

**Authoritative prior art recovered.** Alex Deucher, reviewed by Christian König, January 2015 Radeon VM-flush corrections for CIK (upstream 3a01fd367e09ebf05d75a000407364e7ebe2b678, https://lkml.rescloud.iu.edu/hypermail/linux/kernel/1502.0/04135.html), SI (https://lkml.iu.edu/1502.0/04136.html), and Cayman/Aruba (upstream cbfc35b90f3b4853d1eb9fcb82e99531d6a1c629, https://lists.ubuntu.com/archives/kernel-team/2015-February/053721.html) explain that GPU-initiated VM invalidation is non-atomic and a VM-register readback supplies the necessary latency. The CIK patch uses the same unconditional CP and SDMA comparison pattern found in the pinned GFX8/SDMA3 donors. This is strong historical evidence of deliberate ordered-readback semantics, not proof of a defect in the unconditional predicate. It is not a documented Polaris-specific worst-case bound, an acknowledgement of every relevant translation, or evidence of a healthy engine under the original fault. Retain original sequence and avoid invented register writes. The remaining live producer obligation is qualified Polaris-specific ordering/scope plus truthful completion provenance and producer exclusion.

**QI owner obstruction strengthened.** Exact v7.3 drivers/iommu/intel/dmar.c blob ba675b08cd2089b99030124e62df620dc9f9f984: qi_check_fault on matching IQE copies the original wait descriptor into the erroneous descriptor slot and clears the fault. Thus a status address can potentially be referenced by two wait descriptors. Merely seeing QI_DONE after a fault is not a proof that the last possible write to that address is retired, and it cannot restore semantic success of the replaced invalidation. The legacy reclaim_free_desc advances a contiguous free prefix. Any bounded variant must retain the descriptor span and completion allocation, preserve ownership through late writes and fault substitution, and not reclaim a later completed span past an uncertain earlier owner. Fault uncertainty after a caller deadline remains possible. dmar_disable_qi waits for head/tail equality up to a timeout and then attempts disable; dmar_reenable_qi calls it and re-enables, while the IOMMU destruction path frees descriptor/status storage. These are additional original owner boundaries; a local timeout wrapper cannot establish them. The queue is shared by other requesters and interrupt-remapping users; no device-local authority to disable/reinitialize it is established.

Intel VT-d architecture specification rev 5.0, §§6.5.2, 6.5.2.11–12, 6.5.4 (https://cdrdv2-public.intel.com/831418/vt-directed-io-spec.pdf): head/tail equality plus completed final wait is required for ordinary QI quiescence; fetching a descriptor is distinct from completing it. IQE stalls further fetch and already fetched work can continue; ITE has its own abort/restart contract. The status write is a hardware memory access. Read/write drain has the previously stated remapped root-complex scope. Public indexed text was accessible; full PDF open and page screenshots failed, so no visual verification claimed. These semantics support distinct storage-lifetime and invalidation-success obligations, not a new unconditional fallback.

**Executed CPU oracle:** scripts/gfx803_qi_owner_model.py, commit 87c58b72bb8194db04fab49298ccecc06e79f2d3, exact Git blob 0d15a092dccf8da844e057f8604595bd0d0450c5. Local timeout 90 python scripts/gfx803_qi_owner_model.py passed 1,156 reachable states and 12,366 checked transitions at depth 10, with explicit two-write fault, later-completion blocked by earlier uncertain prefix, stale ticket and deadline-before-fault controls. Small abstract seven-slot ring, one command plus wait per batch and at most one modeled fault substitution per batch; supplied last-wait proof is an abstract premise. Not a native implementation, concurrency proof, hardware observation, full QI error model or authenticated receipt. No host witness minted. Failed completion cannot become success merely because storage later becomes reclaimable. Native design requires a separate persistent submission owner and actual ordered final-completion producer; no ordinary reclaim or queue re-enable on deadline alone. A bounded failure return still cannot satisfy mandatory MMU completion absent a supported total fallback.

**Actual board evidence:** historical user-reported Polaris10 initialization on 2026-12-05 identifies BDF 0000:01:00.0, not a current topology or isolation receipt. No actual board/subsystem identity, linked remapping-unit CAP/ECAP output, independent _PR3/BOCO supply/wake contract or full target donor acquired. Do not infer board capability from CPU VT-d support or another GPU's configuration. The existing passive v2 preflight remains the acquisition owner; no request for active GPU execution. The local environment still has only 6.12 kernel headers and lacks bc/flex/bison; actual native compilation remains blocked. No native driver patch/profile change, physical release, deployment, or readmission.

**Remaining producer cut:** (1) qualify supported final-wait/queue ownership and bounds at the original remapper owner, including fault and disable/re-enable paths, (2) obtain actual platform evidence for complete independent local isolation and wake exclusion, (3) qualify Polaris-specific live ordering and all-access retirement, (4) only then join the supported mechanism to mandatory notifier and original owner consumers. The abstract storage oracle is a test contract for the native implementation, not completion of C3/C4.

### FMM original-owner continuation — Phase A2/C4

See [reference and CPU receipt](receipts/gfx803_rocr_fmm_reference_replay_20261210.json). The original FMM candidate's 21/21 exact unique hunks compose independently of all 14 base ROCr patches, closing the last reference-only A2 item. The compiled 4096-case stub leaf control confirms handle consumption and sticky failure at fmm_release_locked, not all FMM lifecycle or DMA safety. In the actual composed fmm.c (reference blob 650522ff4c0f87808bc04a882e6e4c9fb5208fd4, candidate d005bcbfc53e3ff8049cddab0ba322b90ffc1bcb), allocation failure rollback in fmm_allocate_memory_object still removes an object after failed frees; original callers discard __fmm_release errors, IPC/dma-buf export lacks lifetime exclusion across the operation, and scratch parent release drops exclusion between child teardown and range release. These must join existing public API rundown and native C3/C4 physical retirement, not be counted as already solved by the local release leaf. Actual target donor and physical producer evidence remain unavailable. No native driver or manifest change, no hardware qualification or admission.


### C3 upstream QI reconciliation and actual-platform scope acquisition — 10 December 2026

**Reuse the actual upstream correction before developing another QI mechanism.** Guanghui Feng, Lu Baolu and Joerg Roedel, torvalds/linux commit 754d07b940c4ce025fab022b548fb5c3d11bf766, "iommu/vt-d: Fix IQE handling to cover all descriptors in submission range" (September 2026, https://github.com/torvalds/linux/commit/754d07b940c4ce025fab022b548fb5c3d11bf766 ; pull-request posting https://lkml.rescloud.iu.edu/2609.3/07918.html). Retrieved actual commit and original source, replayed both hunks with unique exact context against v7.3 dmar.c blob ba675b08cd2089b99030124e62df620dc9f9f984; entire resulting file equals the upstream commit's postimage 6377ba97a9ea6b3f237bf843a54b3a6e48584e3a. Retained attributed reference-only patch in patches/linux/reference/gfx803-upstream-vtd-iqe-drain-754d07b9.patch (7918559e6dd58d5e9b5834d394d359a91f5d9509). Also independently fetched gregkh/linux:v7.3.7 dmar.c: exact same postimage blob 6377ba97a9ea6b3f237bf843a54b3a6e48584e3a. Thus the correction already exists in upstream stable v7.3.7; the incident kernel was 7.3.7-2-cachyos-bore, whereas the prior staging donor was 7.3.0-2. The exact CachyOS deployed source/binary has not been acquired; do not assert it either contains or lacks this correction. Reference patch must not be staged twice; outside all qualification/deployment manifests. No redundant base replay.

The merged correction supplies a fenced final-wait drain on the successful IQE recovery path, preserving operation failure as distinct from queue cleanup. It does not supply our stronger persistent timeout ownership and mandatory fallback contract. Inspected the unchanged qi_submit_sync exit and original remapper destruction/re-enable owners: unsuccessful drain does not establish final completion; native reclamation still follows the error path. Ordinary submission space wait, shared queue synchronization and retry are not proven bounded. Original v7.3 iommu.h IOMMU_WAIT_OP has whole-host panic on register-operation deadline, not a GPU-local recovery mechanism; do not introduce panic as a silent substitute for requested recovery. Seven native void wrappers in dmar.c (qi_global_iec, qi_flush_context, qi_flush_iotlb, qi_flush_dev_iotlb, qi_flush_piotlb_all, qi_flush_dev_iotlb_pasid, qi_flush_pasid_cache) call qi_submit_sync without consuming its result. Hence an isolated new bounded error return cannot be adopted as a shared-remapper contract until those mandatory call chains and parent disable/free/re-enable semantics are addressed. The remapper itself has other requesters and IRQ-remapping users. No safe independent local fallback for every admitted failure state established; no new native fault-path implementation promoted. This is not a claim that the upstream fix is ineffective; distinguish successful cleanup from the remaining failed-drain contract. Public Intel ordering snippets consulted; full PDF open failed, so no page verification claimed.

**Target-class historical evidence recovered:** prior user-provided June 20/29 2025 workstation logs identify MSI Z270M MORTAR (MS-7A69), BIOS 1.60 (2018-06-29), i7-7700K, GPU 0000:01:00.0 1002:67df subsystem 1043:0519, audio companion 0000:01:00.1 1002:aaf0. December 11 2025 logs independently report the same GPU subsystem and VBIOS 115-D000PIL-100; February 2026 logs report the same BDF. Historical default translated domain and PME/power-resource messages are not current remapping-unit or rail evidence. Other systems exist in historical logs; match actual DMI/PCI/firmware identity to current boot before adopting. Original logs not mounted in this execution; recovered historical conversation evidence, not a fresh raw artifact. MSI board documentation https://www.msi.com/Motherboard/Z270M-MORTAR/Specification and manual https://www.manualslib.com/manual/1311567/Msi-Z270m-Mortar.html confirm slot topology and describe system wake on PCIe activity; no independently switchable full GPU supply/wake-exclusion contract established. No assertion of absent _PR3 from documentation silence.

Native source correction to acquisition scope: amdgpu_device_init_pcie_links (v7.3 amdgpu_device.c blob 9269e780feb730d881697b0663318718c777d98a) chooses the upstream non-ATI link partner, skipping internal ATI bridges. amdgpu_device_ip_early_init tests pci_pr3_present on that link partner, not necessarily the GPU endpoint. pci_pr3_present (drivers/pci/pci.c d79d2ee4ac69b325ab0b05aab5d0fc4d18b5e410) requires ACPI companion power resources plus _PR3 method existence. Actual kernel exposes nonempty ACPI resource lists via drivers/acpi/power.c 23a4e207a01eb33cfcc1378e89d7cdb120bd045d and ABI Documentation/ABI/testing/sysfs-devices-power_resources_D3hot 3df32c20addf5b5c3e0abcdb6411e7bdc6e8e18c. These are exported relationships, not measured rail removal; missing lists may be empty, absent or unexposed.

**Implemented passive v3 acquisition:** scripts/gfx803_pci_topology_preflight.py now joins exported D0/D1/D2/D3hot/wakeup resource identities over all enumerated companion functions and upstream bridges, and captures non-serial DMI board/vendor/BIOS metadata. Reverse resource-users relation retains function/bridge and state; absent, broken, oversized, external or incomplete resource links are unknown. No AML evaluation, config/BAR read, runtime power operation or wake-control write. No claim of complete ACPI dependency graph, _PR3 presence or absence, auxiliary PSU coverage, actual isolation or wake exclusion. All previous authority flags remain false and new complete_power_coverage and wake_exclusion_proven false. Tests use synthetic sysfs only. Reused exact prior local blobs, executed timeout 90s python -m unittest discover -s tests -p test_gfx803_pci_topology_preflight.py -v: 22/22 pass in 0.080 s (17 retained + 5 new). Committed script 45a8b7efdb64922cc92824ea29381de439378680 blob 601ee356b5a9920b61cec60954efeb95e34b75d2 and tests fdf93d26188ba85a72a9b66c231b1e8b0a0707ea blob 61ab11bf53cfa373cce5185b74d7bec20856a726 exactly equal local tested blobs. No target report acquired.

**C3/C4 disposition:** upstream successful IQE drain producer identified and pinned (including stable 7.3.7); actual deployed equivalence, persistent native failed-submission ownership and legal mandatory failure propagation remain open. Board identity acquisition materially advanced from historical logs and passive firmware-link collection; actual same-boot board/remapper/rail and peer scope open. Polaris-specific live cessation unchanged. No new kernel implementation of persistent QI ownership, physical MMU completion, build or GPU test in this cut. All three previously completed reference profiles remain unchanged. Exact target donor remains unavailable in container; only 6.12 kernel headers and no bc/flex/bison. No deployment, reset or admission.


### Original ownership interval cut — C1/C4 native export and C3 remapper boundary

Actual ROCr FMM candidate defect and source correction: the original hsakmt_fmm_export_dma_buf_fd drops the aperture mutex after copying the handle, then submits its export ioctl; hsakmt_fmm_share_memory drops the same lock before dereferencing the object and exporting. The same-aperture release path consumes the handle and may remove the object under that lock. An interleaving can therefore invalidate the lookup before kernel export; this is a stale publication attempt, not proof of a successful stale kernel export or a historical hardware incident. Retain the original aperture lock through the ioctl in both functions, refuse retirement_error/empty/zero handles and use subtraction-based DMA-buf range validation. Preserve existing successful export outputs and error dispositions. hsakmt_validate_nodeid is a direct topology snapshot lookup in original topology.c blob 3ee1256f9ce49ff6c64628bbc56ac0038249bf08; no additional lock in that function. Context/topology destruction, other apertures, external imported/exported backing and native kernel lifetime are separate obligations.

The [excluded native candidate](../patches/rocr/gfx803-fmm-export-owner-candidate.patch) (891542c731f08ac00fd34622c551c2f470d05bce, blob c66d819b547555041770d1a146abf950af90798d) replayed 4/4 exact unique hunks after all 21/21 prior FMM candidate hunks against original ROCm reference fmm.c blob 650522ff4c0f87808bc04a882e6e4c9fb5208fd4. The extracted original and corrected two-function regions matched local tested lengths and FNV-1a (3023/7fbf6f0a, 3494/104bdd14); local actual git apply --check and git apply succeeded on a synthetic composed preimage. The [fixture runner](../scripts/gfx803_fmm_export_owner_mock.py) and [C fixture](../tests/fixtures/gfx803_fmm_export_owner.c) were executed together locally under the 90 s bound, 28,800/28,800 stub cases passed; both old functions reached unlocked export callbacks, neither corrected one did. Script/fixture blobs exactly match tested local files. This is not a native ROCr build, real lock/race test or a full donor checkout. The candidate remains outside the unchanged qualification manifest until full context/rundown and lock-order review.

Geometry: the [sequence diagram](diagrams/gfx803-fmm-export-owner.puml) records the same inspected visual proof (local Graphviz SVG/PNG generated and viewed). For a live lookup l, kernel export c and retirement r under the same mutex, the two critical intervals are disjoint. If l precedes r, holding the export lock through c forces c to precede r; the old sequence permits l < r < c. The [finite interleaving control](../scripts/gfx803_fmm_export_interleavings.py) actually enumerated 5 old legal mutex schedules (2 stale attempts), and 2 corrected schedules (0 stale attempts). The [Lean proof source](../formal/Gfx803Ownership.lean) gives an explicit old counterexample and an order proof for arbitrary natural event positions, plus the already identified three-disposition mandatory-stall barrier. Lean and Agda are not available locally; proof source written without sorry/postulates, not kernel-verified. The existing Python assembly is still the model owner, no new physical authority. No separate DASHI mathematics PR needed for this platform-specific proof.

**C3 controlling earlier boundary:** the existing restricted terminal VT-d candidate calls __iommu_attach_device(blocking_domain, dev, old) before its checked terminal drain. In the actual v7.3 Intel source (iommu.c blob 2e3b3ab216f8f51d1dcfc7f24755f76ed300a561), blocking_domain_attach_dev calls void device_block_translation then returns 0. That function calls domain_context_clear for legacy mode; domain_context_clear_one clears present, calls void intel_context_flush_no_pasid, then clears the context entry. Original pasid.c blob e4f24d3f19a61a366ad6b41db90d267c255b403f shows this helper calls void flush_context and flush_iotlb and device-TLB flush. device_block_translation then clears domain_attached, removes the domain list link, calls domain_detach_iommu and clears info->domain. domain_detach_iommu under did_lock frees the DID, erases iommu_array and frees the refcount record on last reference. domain_attach_iommu allocates from the same IDA under did_lock; another domain can obtain the ID after that point. The terminal candidate's later checked global context/IOTLB drain cannot retroactively retain the original DID or prevent early reuse if earlier void invalidation failed. The group mutex is not the shared remapper DID lifetime lock. This is an actual source-order/owner obstruction, not an observation of physical stale DMA or proof of a particular allocator reuse schedule. The earlier attachment can itself block in legacy QI, so bounding the later checked submissions alone does not bound the transaction.

The required weld is before original detach, not another postcheck: preserve the original domain, DID, mapping and context identity through checked context/translation completion (or supported independent isolation), with explicit original-owner disposition on failure. Do not simply add an extra domain ref that survives into an unqualified generic domain-free path. The native shared-remapper failure and mandatory caller lifetime contract still needs implementation; no new QI patch or release gate promoted. FMM export correction closes a concrete local candidate edge but does not discharge C3 or mandatory MMU. Actual deployed donors and target physical receipts remain unavailable. All three current reference profiles unchanged; no GPU execution, CI, installation, reset or admission.


## 15 December — reduced physical max-cut and exact checked snapshot

The controlling architecture is unchanged. The December 12 reconciliation
(89fb2d96) is already in the branch. Comparing it with ff25e2cf shows no
subsequent native recovery patch-file changes. Existing reported build and
linkage remain credited: 30 staged joined Linux patches, 28 phases, 26
objects, vmlinux and amdgpu.ko linkage; 15 ROCr patches, hsakmt and HSA ELF
linkage; historical separate SMP dma-buf-fence 13/13. See
[Linux linkage](receipts/gfx803_joined_operator_linkage_20261212.json),
[ROCr build](receipts/gfx803_rocr_operator_native_build_20261212.json) and
[SMP regression](receipts/gfx803_operator_smp_and_lila_preparation_20261212.json).
These are operator reports, not independently reopened raw receipts. The
CachyOS 7.3.0-2 donor, current installed kernel, and historical DRM test
profile are distinct. No unchanged rebuild, deployment or GPU run requested.

### Forward/backward join

See the [retirement activity diagram](diagrams/gfx803-retirement-cut.puml).
Start with the original retained memory, mappings, IDs, and publication
owners. Work backward from release: every relevant previously issued
access must have ceased, with original ownership maintained until that
event; mandatory MMU access must have ceased before callback return.
A successful software fence is only one source of evidence. Local GPU
writer and translation completion and scoped host DMA completion must
still be supplied by their actual native owners. Release is not authorized
if evidence is missing, stale or failed. This does not provide a legal
bounded disposition for every mandatory failure path.

### Concrete native consumer defect

The checked-clone candidate in gfx803-gpuvm-checked-fence-release-rfc.patch
uses the ordinary amdgpu_sync_fence insertion helper. Original Linux v7.3
amdgpu_sync.c (blob d6ae9974c952ee9b8d4fdbbbd78a046b32e4f31a) uses a hash
bucket collector for scheduling, which can replace signaled entries or
coalesce by context. A checked clone is a different consumer: its exact
retained dependency inventory must survive into checked wait.

The [isolated correction](../patches/linux/gfx803-checked-sync-exact-clone-candidate.patch)
copies the already-retained entries directly into an empty private
destination. It preserves source refs and statuses; allocation failure
frees only the private partial clone. Refuse an aliased or nonempty
destination. Existing mem->lock serializes the actual sync clone caller.
Ordinary scheduling insertion is unchanged. This does not recover fences
already discarded before the snapshot, guarantee bounded wait, establish
physical completion, or authorize release on its own.

The new hunk's exact preimage matches the prior checked-fence patch
postimage. The [CPU test](../tests/test_gfx803_checked_sync_exact_clone.py)
extracts and compiles both leaf bodies with C11 and stubbed hash/refcount
primitives. 324 exhaustive combinations and five boundary controls pass;
allocation failure at each position returns an empty clone with original
refs intact. The old leaf fails the exact-inventory control under the
fixture's scheduling collector. The candidate patch and final tested
test blob are e47ce439fd52087a781760286f2b6693d73471fd and
9c60d584559ee86674dc4ec4486f4a4d0a57ad2e. Local runtime 0.117 s.
Not a complete native kernel replay, real kernel concurrency test, or
physical acceptance. The diagram was rendered with Graphviz and visually
inspected; PlantUML source records the same flow. The existing
[Lean owner](../formal/Gfx803Ownership.lean) now expresses snapshot
preservation, failure rejection and the late-completion ordering
constraint. Lean not installed; no kernel verification claimed.

### P0 status and next exact native work

| Cut | Existing paid work | Remaining original-owner obligation |
| --- | --- | --- |
| A — physical producers | scoped HWS query, VM publication/readback, ordered fence/status, host drain candidate | complete local writer/translation proof; checked VT-d completion before original DID/domain release |
| B — lifetime domination | pin/SG escrow, GTT retention, publication ownership, checked fence consumer | complete SG/IOVA/GTT/VRAM/PT ownership across mandatory parent and notifier paths; no later proof can pay an earlier release |
| C — transaction | supplied-witness model, reconstruction and native restart candidates | authenticated same-scope evidence, native release and fresh-generation reconstruction, mandatory failure disposition |
| Acceptance | joined Linux and ROCr builds/linkage, historical SMP test, bounded same-boot compute | exact deployed identity and applicable current native/physical acceptance; do not conflate normal operation with general fault recovery |

The new source correction is excluded from existing ordered build profiles.
Do not invalidate completed compiled artifacts or promote this new code
without exact contextual composition and native validation. No native
positive physical producer was completed by this correction. The VT-d
pre-detach ownership cut and local ASIC completion remain the highest
priority; the earlier checked post-detach drain cannot retroactively
protect the original DID. Keep the existing software/operational admission
paths separate. No new GPU execution, reboot or host fallback.

### 15 December — C3 original-owner pre-detach candidate

The earlier terminal candidate performed its checked legacy VT-d drain
after ordinary blocking-domain attach, which could already have retired
the original attachment's DID. The new [excluded source candidate](../patches/linux/gfx803-vtd-pre-detach-completion-candidate.patch)
reuses the same checked native operations but places them before that
ordinary detach, with the attached domain and exact cleared context
identity checked between stages. The original live attachment reference
is retained rather than allocating a new DID or manufacturing a second
domain owner. Error before detach returns without invoking detach in
this call; a final post-detach readback error is distinct from that
case. Repeated calls with an already blocked or absent initial context
do not create fresh success authority.

The candidate is deliberately disconnected from mandatory AMDGPU PCI
remove: that void caller cannot keep the original ownership alive on
failure. This is NOT a complete failure-containment implementation.
In particular, an error after context publication is cleared still
requires the original owner to dominate all later detach/free paths.
Group locking does not independently acquire shared remapper/QI lifetime;
QI error/timeout ownership, the duplicate native detach invalidation,
full publication exclusion, and real hardware acceptance remain open.
There is no new runtime caller, release authorization or deployment
promotion. Existing compiled profiles remain unchanged.

Original source provenance: Linux v7.3 drivers/iommu/iommu.c blob
cd1bca7ede9af63b5817ddf0d666ee138438c836, Intel iommu.c blob
2e3b3ab216f8f51d1dcfc7f24755f76ed300a561, Intel iommu.h blob
23dbe6c24439fe76310d08b64d2f64c7c9db4418, AMDGPU amdgpu_drv.c blob
d9d794a7db96482e56339b5855b08b02788527a4. The prior candidate
gfx803-terminal-vtd-dma-isolation-candidate.patch remains unchanged.
The new three contextual hunks replayed against those original source
files after the corresponding predecessor sections. Intel VT-d
Architecture Specification rev. 3.4, D51397-014 §§6.5.2 and 6.5.4
defines the scoped remapping drain, not GPU-local access cessation
([specification mirror](https://kib.kiev.ua/x86docs/Intel/VT-d/D51397-014.pdf)).
The upstream IQE reference already retained in the repo is still not
a qualified persistent failure-owner implementation. No new
Polaris-specific positive completion specification found.

Testing: both exact new function regions compiled locally against the
[CPU fixture](../tests/fixtures/gfx803_vtd_pre_detach.c); 21 fallible call boundaries, 14
intermediate state changes, six scope refusals, and two success/repeat
controls passed. The generic and Intel region SHA-256 values are
6d61f716a438f10ca469320786424e79d3e7ead74b7fe856ffb06721451aa321
and b01fa26033b67eaa5cee90f0573c31ffdeb275a1d9d0850428b3af4e65df9de1;
the fixture's Git blob is 13c2fb02ff21d281ea5fb3feb6133b4ec1875591.
The [reproduction test](../tests/test_gfx803_vtd_pre_detach.py) extracts the same two regions
from the contextual patch, not from a new production implementation.
The fixture simulates callbacks and asserts ordering; it does not
perform PCI, DMA, IOMMU or GPU operations or model real concurrency.

The [activity diagram](diagrams/gfx803-vtd-pre-detach.puml) records the
same inspected Graphviz visualization. The existing Lean file models
the actual Boolean detach-call reachability cut (not hardware success).
Lean was not run. This moves C3's local source ordering to candidate
and CPU-tested; durable native ownership through mandatory failure
and successful physical retirement remain open. No changes to prior
qualified builds, no installation or reboot.

### Original QI producer audit — 15 December continuation

The original [Linux v7.3 Intel dmar.c](https://github.com/torvalds/linux/blob/v7.3/drivers/iommu/intel/dmar.c)
(blob ba675b08cd2089b99030124e62df620dc9f9f984, functions
qi_check_fault and qi_submit_sync) sharpens the existing C3 original-owner
cut. The generic submit returns 0 if its sampled qi pointer is absent.
The free-slot loop and completion loop have no local bounded failure
return; -EAGAIN restarts the submission. On IQE at the first descriptor,
qi_check_fault substitutes a copy of the wait descriptor at the faulting
slot, clears IQE and returns -EINVAL. The submit path then marks the
submission's descriptors including the wait-status slot QI_FREE and
reclaims. A checked caller cannot infer from that return that the original
wait-status write has ceased, or that the shared QI storage will survive
a hypothetical timeout. This is a source-level ordering obligation, not
an observed hardware corruption or attribution of the historical GPU fault.

The same donor's dmar_disable_qi holds register_lock, not the submission
q_lock, waits for head/tail only up to DMAR_OPERATION_TIMEOUT and then
disables QI. A sampled qi pointer plus a before/after enable readback is
therefore not an independently acquired remapper/QI lifetime. The producer
must retain original descriptor/status backing, exclude queue
disable/reinitialization and reuse through the entire checked transaction,
and distinguish hardware cessation from a refused/aborted submission.
No new timeout, slot reclaim, copied wait descriptor, reset or failure
return is sufficient alone.

The original [GFX8 GMC owner](https://github.com/torvalds/linux/blob/v7.3/drivers/gpu/drm/amd/amdgpu/gmc_v8_0.c)
(blob 64ebedc595b5005bd32963d3d9513b27e1031849) still exposes PASID
invalidation as a void request plus response read, VMID invalidation as a
request alone, and ring emission as a register write. None of these
source operations establishes a fresh generation-bound positive ASIC
completion witness without further hardware semantics.

No kernel patch or build profile changed in this tranche. Retain the
existing excluded pre-detach candidate and historical linkage; the
three physical cuts and mandatory failure disposition remain open.


### Native detach and remapper destruction — 15 December framework continuation

The original Linux v7.3 Intel iommu.c blocking_domain_attach_dev calls
device_block_translation, which unassigns cache tags and calls
domain_context_clear/domain_context_clear_one. The latter checks whether
the context pointer exists, not whether its present bit was already
cleared; it issues the ordinary void intel_context_flush_no_pasid
before clearing the entry. A checked pre-detach drain therefore does not
by itself remove the subsequent ordinary unqualified flush from the
native attachment path. The same path can remove the domain and free its
DID on final domain_detach_iommu. The original dmar.c free_iommu removes
registration and directly frees the QI descriptor pages, status array
and QI object. A native retention contract must reach these destruction
owners, not simply hold a software copy of the request.

Retain the existing upstream IQE-drain reference and the excluded
pre-detach candidate; do not substitute a new timeout or promote the
existing fixture results. No new kernel patch or physical evidence was
produced in this factory tranche. Complete local writer and translation
cessation, original host DMA completion, mandatory failure ownership
and restoration remain open.


### Remapper global lock boundary — native dependency continuation

Original v7.3 dmar.c (ba675b08cd2089b99030124e62df620dc9f9f984)
places ACPI DRHD hotplug removal under dmar_global_lock write ownership
(lines 2427–2432); dmar_hp_release_drhd removes the DRHD from its RCU
list and frees it (2305–2318). This is a relevant forward owner for the
normal hotplug destruction path. It is not the complete QI lifetime cut.
Original irq_remapping.c (25c26f706984a403a960c4758657b2cab870a9a4,
lines 68–77) explicitly relies on single-threaded IRQ-disabled remap
enable/disable/reenable paths without dmar_global_lock, and the reenable
path calls dmar_reenable_qi (1033–1040). iommu.c (2e3b3ab216f8f51d1dcfc7f24755f76ed300a561,
2680–2686) drops dmar_global_lock before device probe to avoid a lock
order issue. Therefore adding a blocking read acquisition inside the
group-locked terminal callback is not an established complete solution.
The scope must include actual PM/IRQ-remap exclusion and the original
domain/DID release and QI failure owners; a temporary read lock cannot
dominate later mandatory teardown after failure. No new kernel source
candidate or qualification promotion. Keep C3 and the other physical
cuts open.

### Native retirement consumer and IQE storage retention — 15 December

Two excluded native source candidates now advance the original ownership
path, without changing the active series:

* [Checked detach consumer](../patches/linux/gfx803-vtd-checked-detach-consumer-candidate.patch)
  follows the pre-detach completion candidate. On positive checked completion,
  the Intel callback consumes the original cleared context and domain/DID
  using native removal operations, rather than entering ordinary attachment
  and issuing a second unchecked context invalidation. Pre-release PCI
  command/BME readback is retained; generic bookkeeping follows success.
* [IQE timeout retention](../patches/linux/gfx803-vtd-iqe-timeout-retain-candidate.patch)
  follows the exact retained upstream IQE drain reference (754d07b9). On
  failed final drain the original batch is not marked QI_FREE. Late QI_DONE
  is not QI_FREE. Earlier already-free contiguous slots can still be
  reclaimed, and failure remains failure.

[CPU receipt](receipts/gfx803_native_retirement_framework_cpu_20261215.json):
3 detach hunks, 2 upstream IQE reference hunks and 6 retention hunks matched
their original contexts; compiled leaf fixtures passed 1 positive and 9
refusal controls, and 129536 ring controls (256 starting indices, 253 batch
lengths, both outcomes). These are not native kernel compilation or a
hardware wait proof. No active consumer was changed.

Remaining: a retained failed batch can exhaust the ring; ITE and all
mandatory callers, original remapper lifetime through PM/IRQ reinit and
destruction, bounded failure containment, GPU-local writer/translation
cessation and fresh-generation restoration remain open. Neither candidate
authorizes deployment, GPU fault injection, physical admission or reboot.

### Original QI backing owner and terminal admission — 15 December later continuation

Two additional excluded native candidates extend the earlier IQE retention
leaf, not the active series:

* [Backing owner](../patches/linux/gfx803-vtd-iqe-backing-owner-candidate.patch):
  sticky unresolved state is initialized in the original allocation and
  published under q_lock when a final drain fails. The original destructor
  transfers the actual q_inval, descriptor pages and status array to a
  permanent quarantine list rather than freeing these addresses. Fallible
  enable/re-enable and DRHD hotplug owners refuse sticky unresolved state;
  IRQ remap re-enable propagates the checked error.
* [Terminal admission](../patches/linux/gfx803-vtd-iqe-terminal-admission-candidate.patch):
  a subsequent successful invalidation cannot clear the sticky failure;
  the original checked terminal-ready callback refuses it. Replacement
  allocation for the same physical MMIO identity is refused while the
  original storage is on the quarantine list.

Ten backing-owner and two terminal-admission hunks matched exact original
preimages (the earlier IQE and pre-detach candidates are prerequisites).
The CPU release fixture executed null, two distinct retained allocations,
repeat and clean release controls; the exact leaf is 864 bytes. See
[receipt](receipts/gfx803_native_backing_sdk_cpu_20261215.json).

Scope: no actual remapper concurrency, no proved PM or IRQ serialization,
no native kernel build. Quarantine retains original ring backing only,
not the domain/DID, MMIO, parent device or all DMA allocations. It is
permanent until a distinct qualified cessation/reclamation owner is
implemented; resource exhaustion and mandatory failure propagation remain
open. The three physical cuts, original domain/parent lifetime and
fresh-generation restoration remain open. Do not deploy these candidates.
