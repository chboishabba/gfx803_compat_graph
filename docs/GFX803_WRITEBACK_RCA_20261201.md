# Writeback and query-status RCA — 1 December 2026

Retained November journal blob c26f8b400618dcbbd95916c2495b4848578742b6: qcm fence wait loop timeout line 334 before second BACO; 58 soft recovered messages (39 gfx, 19 compute), no fence fallback expiry warning or explicit writeback error. March WhisperX note documents HSA signal waits and copy adjacency, distinct mechanism. No raw writeback contents or origin evidence.

Upstream v7.3 amdgpu_wb.c blob 8b7061c94ccd6ee4cbc68692b8bcc25ec6408c11 allocates GTT WB BO. gfx_v8_0.c blob 7f91186ef1d1e16135e2fe004f874cdda9d4e911 gfx double EOP (dummy seq-1 then real seq) explicitly cache flush workaround; compute RELEASE_MEM, KIQ confirmed WRITE_DATA; pipeline WAIT_REG_MEM equality. amdgpu_ring.c blob 5922406d0a03ac48b3cbaa92d74915d2acfef91d soft recovery sets -ENODATA on pending fence before waiting for signaled. No hardware success inference.

KFD VI pm_query_status_vi (blob 1f0b8ef7c9663f75c8d1b94baaedd70a54b101bc) encodes fence_only_after_write_ack, full 64-bit address and token. DQM blob 4594824985e1eff3cb1cde0726553b25ad1bab3e allocates fence via GTT suballocator, initializes 10, mb, sends query ignoring return, waits equality 100. kfd_priv.h blob 435bf26929680c8a6e5e730de45427f377948add confirms fixed tokens. pm_send_query_status returns acquire/encode/submit errors (acquire return ignored but NULL checked); kq_submit_packet FED error before publication, no rollback. Existing errno RFC retained, not duplicate. Current packet manager lock and DQM serialization do not alone prove a previous timed-out GPU write is retired before reuse. Conditional ABA: a late prior write of 100 to same/reused backing could satisfy a new wait; requires actual late write and reuse, not observed. Unique tokens alone do not prove DMA retirement or safe free. Need allocation generation, attempt, HIQ publication, firmware consumption, writeback origin, read value and status; verify source of backing and teardown before patching protocol.

Extend existing HIQ lifetime module with abstract per-attempt witness and six negative/positive tests. Matching fixed token without origin proof remains unadmitted. Caller-supplied witness not authenticated, no live trace; no change to kernel protocol. Existing preemption() remains legacy abstract errno model, not full admission. Next integrate witness into endpoint and fix Linux dma_fence status semantics separately (positive successful, zero pending, negative error). No GPU execution, case4 frozen. Tests written not executed.


## Completion origin weld

Exact upstream v7.3 include/linux/dma-fence.h blob ffa99b930843e2d1eaf62e042eb4716a89bd889a: status 0 pending, 1 success, negative error. Corrected VMReceipt, require explicit hardware origin for positive completion; pending does not fault, new submission revokes same-kind readiness and outstanding operations block admission. RecoveryEndpoint now requires per-chain current epoch query witness bound to live owned fence allocation; stale, freed, dirty, retired or quarantined allocation cannot certify. Reset/rebind clear query witnesses. Six additional tests written, prior tests migrated. This is conservative abstract supplied evidence, not authenticated hardware proof. GART CPU programming versus actual DMA fences, shared flush/PASID fence, dependency ordering, healthy exposed owner admission and fresh allocation registration still need correction. No tests executed, no GPU or kernel operation.


## GTT backing lifetime

See [backing audit](GFX803_GTT_BACKING_RECOVERY_20261201.md). stop_cpsch frees fence suballocation despite failed unmap; pool overlap witness added to existing Owner. Actual stale write unobserved, tests unexecuted, exact deployed source and complete retirement correction open.


## HIQ publication cache policy

See [HIQ audit](GFX803_HIQ_PUBLICATION_RCA_20261201.md). Existing WC policy and publication barriers identified; narrow FED pre-publication rollback RFC, caller batching audit and exact deployed validation pending. No execution.
