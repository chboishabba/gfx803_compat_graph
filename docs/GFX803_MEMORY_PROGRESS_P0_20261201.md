# P0-M memory transaction progress — 1 December

Parallel to P0-H and kernel correction. Original journal has zero SDMA mentions and no PCIe AER error match; GART enable is not per-VM validity. Post-reset VMID7/PASID7 and VMID7/PASID15 TC3 faults do not establish incorrect VMID reuse. March userptr get-pages error, copy/wait adjacency, page-not-present and blocking summary support memory/synchronization sensitivity, not a proved DMA root cause.

Carrier: allocation -> mapping -> submit -> device completion/writeback -> fence -> consume -> retire. Preserve boot/device/run/operation/backing and clock identity; missing evidence is not device nonprogress.

Nine comparison lanes in gfx803_memory_progress.py: host control, resident compute, H2D/D2H/D2D, SDMA route, blocking, allocation and pinning. CPU control only executable, bounded 1 MiB / 64 copies, stable or renewed buffers, exact byte comparison and stage receipts. GPU lanes declarative; no automatic launches. Host-progress observer can run independently; join same boot and monotonic intervals without causal promotion. Existing WhisperX dma_light lane only disables copy tracing, not SDMA, so do not treat as an engine isolation control.

Next: integrate actual GPU normal-operation probe implementation with runtime provenance and independently observed engine route, scope memory verification readback separately, stop on anomalies, no pressure escalation or case4 replay; independent recoverable hardware required for deliberately fault-provoking validation. Source-written seven tests, not executed. No kernel patch or hardware result in this cut.
