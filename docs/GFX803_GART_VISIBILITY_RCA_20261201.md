# GFX8 GART visibility recovery — 1 December 2026

Upstream v7.3 gmc_v8_0.c blob 64ebedc595b5005bd32963d3d9513b27e1031849: mc_program initializes HDP, warns and continues on two MC idle waits. hw_init loads Polaris MC firmware with checked return then gart_enable. gart_enable calls gtt_mgr_recover before programming L1/L2, global invalidate bits, context0 table and initial context1-15 table bases, then VMID0 invalidate request. resume resets all VMIDs. gtt_mgr blob 6219233ff712706af2a564b1e1525acc91d54937 iterates known GTT nodes under spinlock, skips WITHOUT_BO color. TTM blob 83968886c29a644c734f87dcccb6bd2e8b7a94f3 recover skips absent ttm, binds from DMA array, sets bound=true. GART blob c4c21dbbbdbf800599e6b899324a5a8d29032e05 bind/map void, skip absent ptr or failed drm_dev_enter; not an authenticated mapping inventory. GFX8 VMID flush writes request only, PASID flush reads response without checking bits. Do not assert missing acknowledgement bug without hardware register semantics.

vi.c blob e926d09128e0b0d92ea3c4b8ec2d2188c23f9456 direct HDP flush writes then reads register, ring path emits register write. amdgpu_ib.c blob 360e6f00cb7c0aac7dee5de961c5245bb041c164 flush before IB and invalidate before fence; normal path has existing visibility operations. Generic GART invalidate skips HDP flush if reset read trylock fails, but GFX8 gart_enable directly requests VMID0 invalidate, not generic helper. Need establish required ordering from hardware documentation; do not blindly add flush or poll under spinlock/reset writer. KFD direct HIQ path not covered by normal IB flush automatically.

Historical November journal blob c26f8b400618dcbbd95916c2495b4848578742b6 lines 30/343 same 256M table address 0x000000F400380000; lines 33/346 VRAM lost; no MC idle warning or explicit firmware load failure. Address equality not PTE content validity. No new causal attribution.

Existing VMReceipt now models GART CPU-side programming as ordered inventory/PTE/HDP visibility/TLB completion supplied witnesses rather than fictitious DMA fence. Reset/move/rebind revoke stages; repeated BO PTE submission revokes downstream readiness; endpoint rebind clears query evidence. Five tests written, migrated fixtures. These are abstract conservative requirements, not assertion that each hardware step requires an independent explicit acknowledgement. Shared VM flush/PASID fences, pending dependency ordering and exact backing inventory still open. No tests executed, no kernel change or GPU execution.


## HIQ publication cache policy

See [HIQ audit](GFX803_HIQ_PUBLICATION_RCA_20261201.md). Existing WC policy and publication barriers identified; narrow FED pre-publication rollback RFC, caller batching audit and exact deployed validation pending. No execution.
