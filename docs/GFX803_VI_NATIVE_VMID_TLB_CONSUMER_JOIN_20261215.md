# Native VI VMID/TLB consumer join

Source: drivers/gpu/drm/amd/amdkfd/kfd_device_queue_manager.c 4594824985e1eff3cb1cde0726553b25ad1bab3e; drivers/gpu/drm/amd/amdgpu/amdgpu_amdkfd_gfx_v8.c dc74fa26cf022f2055e0ac6f84209448cc5c5236.
Prerequisites: gfx803-parent-retirement-userptr-publication-rfc.patch fe626e19bf231e03f6e7740eb4e08b6ebbf32a3c; gfx803-vi-atc-vmid-ownership-candidate.patch 55b433765b7eec1f09ad00f61fb6d3f83712e0d1; gfx803-vi-atc-process-backing-join-candidate.patch 927e577f96faf86b664c964caaef88bc0dde093b; gfx803-kfd-checked-tlb-dma-unmap-candidate.patch fb6dee22de305b43132a36c11f78022a8b0a6e47.

The native non-HWS allocate, detach and restore paths now propagate reported TLB failures into the original process GPUVM and device GTT sticky retirement errors. Failed allocation keeps the already installed VMID identity and does not enter subsequent queue creation. Failed detach stops before clearing ATC mapping/free-slot publication. Failed restore stops before queue load. ATC and IH identity readback rejects mismatches and invalid samples.

Existing checked helper must be present; native VI flush return is still not verified physical completion. Previously admitted release, mandatory MMU/PCI removal, domain lifetime, firmware writer exclusion and reversible hardware recovery remain open. Targeted source replay only. No kernel compile, GPU run or profile promotion.
