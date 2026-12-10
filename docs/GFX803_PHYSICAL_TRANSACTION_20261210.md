# Polaris native retirement transaction (G2/G3)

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
