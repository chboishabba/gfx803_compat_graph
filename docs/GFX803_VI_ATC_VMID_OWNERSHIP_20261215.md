# VI native translation identity ownership

Pinned Linux v7.3 sources:
- drivers/gpu/drm/amd/amdgpu/amdgpu_gmc.h c0884797dd544b9c3812285920b70d270ac7c39b
- drivers/gpu/drm/amd/amdgpu/gmc_v8_0.c 64ebedc595b5005bd32963d3d9513b27e1031849
- drivers/gpu/drm/amd/amdgpu/amdgpu_amdkfd_gfx_v8.c dc74fa26cf022f2055e0ac6f84209448cc5c5236
- drivers/gpu/drm/amd/amdkfd/kfd_device_queue_manager.c 4594824985e1eff3cb1cde0726553b25ad1bab3e

The original ATC PASID/VMID mapping spins without a bound. Both allocation and deallocation ignore the return. This candidate bounds CPU command acknowledgement, serializes CPU mapping, rejects invalid/preexisting acknowledgement and retains a sticky per-VMID uncertainty bit. Original DQM VMID reservation remains on failure; no queue VMID publication on failed allocation and no free-slot publication on failed detach. The existing integrated KFD GTT latch is consumed.

Limits: original firmware exclusion, actual ASIC TLB invalidation, reset generation, IH readback, KFD process/PDD/BO and TTM/domain ownership, void teardown propagation, and reversible restoration remain open. A zero status before submission is not independent proof of no pending command. No reset clears the new debt. No native build or hardware test; excluded from all active profiles.
