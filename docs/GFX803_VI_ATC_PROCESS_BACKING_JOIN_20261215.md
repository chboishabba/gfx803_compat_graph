# VI ATC failure to original GPUVM owner join

Original source and prerequisite provenance:
- drivers/gpu/drm/amd/amdgpu/amdgpu_amdkfd.h 1b7dc0d3963b80f79881bda5a9bc4d387b7b4aef
- drivers/gpu/drm/amd/amdgpu/amdgpu_amdkfd_gpuvm.c d66881684ee56416d1bc1b0d23c9249138032f39
- drivers/gpu/drm/amd/amdkfd/kfd_device_queue_manager.c 4594824985e1eff3cb1cde0726553b25ad1bab3e
- drivers/gpu/drm/amd/amdkfd/kfd_process_queue_manager.c 4fe40e9fcfc8b3b9d9e655b08ab81300cfcf8a1b
- gfx803-integrated-kfd-retirement-rfc.patch f3a52b59bd5e660f05b67f38d4be415cc3846a46
- gfx803-parent-retirement-userptr-publication-rfc.patch fe626e19bf231e03f6e7740eb4e08b6ebbf32a3c
- gfx803-vi-atc-vmid-ownership-candidate.patch 55b433765b7eec1f09ad00f61fb6d3f83712e0d1

Reuse the existing gpuvm_retirement_error (first failure wins) and GTT retirement latch. Failed ATC allocation/detach now records both. The last queue's native GFX8 destroy propagates failed VMID detach; the process termination consumer records failure before later cleanup. Existing GPUVM free/map/unmap/restore guards and excluded process release consumer can then observe the same sticky error.

The positive ATC path is not physical isolation. The MMU notifier still returns, previously admitted free/unmap may race, and the parent can destroy real device/domain backing. The new code is excluded; no compile or physical acceptance. Targeted prerequisite hunk replay only; full stack reconciliation outstanding.
