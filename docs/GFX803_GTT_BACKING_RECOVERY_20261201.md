# GTT writeback backing lifetime — 1 December 2026

Exact upstream v7.3 kfd_device.c blob 586e640f13dcec27ed1d8da3ddc19f7fa4875e99 allocates one GTT kernel pool and initializes 512-byte suballocator. CPU/GPU addresses derived from same pool offset. kfd_gtt_sa_free clears bitmap and frees descriptor, no retirement check. DQM blob 4594824985e1eff3cb1cde0726553b25ad1bab3e stop_cpsch retains unmap return but unconditionally releases IB, fence suballocation and packet manager. This permits software reuse after unsuccessful teardown; actual late write remains conditional on surviving hardware references and reused offset. No proof historical reuse or DMA corruption.

GART blob c4c21dbbbdbf800599e6b899324a5a8d29032e05 bind maps if ptr non-null; invalidate_tlb does mb, conditional HDP flush under reset read trylock, per-hub VMID0 flush. Suballocation bitmap free is not GART unbind. Need exact reset-writer HDP/visibility contract and backing restoration; do not assume missing flush merely because trylock fails. Existing physical pool can outlive individual KFD objects.

Extended existing Owner with optional pool-relative half-open backing ranges, overlap rejection across live allocation generations, and stale exposure rejection. Old allocations must retire and free before overlap reuse; five CPU regression tests written. Optional backing field preserves legacy fixtures; unlocated allocations cannot establish exhaustive nonaliasing, so no claim of full endpoint admission. Next require exact inventory ranges, device-wide shared pool ownership, generation-scoped retirement and fresh allocation registration; actual kernel cleanup must quarantine all hardware-referenced allocations until safe retirement, not just suppress free in one function. Existing HIQ errno RFC not deployable in isolation. No tests executed, no GPU access, no case4.


## GART visibility reconstruction

See [GART audit](GFX803_GART_VISIBILITY_RCA_20261201.md). Existing GTT rebuild and normal IB HDP operations recovered; GART programming separated from DMA fence completion in VMReceipt. Five tests written, unexecuted. No hardware operation.
