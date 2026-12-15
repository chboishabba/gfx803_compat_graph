# P0-M memory transaction progress — 1 December

Parallel to P0-H and kernel correction. Original journal has zero SDMA mentions and no PCIe AER error match; GART enable is not per-VM validity. Post-reset VMID7/PASID7 and VMID7/PASID15 TC3 faults do not establish incorrect VMID reuse. March userptr get-pages error, copy/wait adjacency, page-not-present and blocking summary support memory/synchronization sensitivity, not a proved DMA root cause.

Carrier: allocation -> mapping -> submit -> device completion/writeback -> fence -> consume -> retire. Preserve boot/device/run/operation/backing and clock identity; missing evidence is not device nonprogress.

Nine comparison lanes in gfx803_memory_progress.py: host control, resident compute, H2D/D2H/D2D, SDMA route, blocking, allocation and pinning. CPU control only executable, bounded 1 MiB / 64 copies, stable or renewed buffers, exact byte comparison and stage receipts. GPU lanes declarative; no automatic launches. Host-progress observer can run independently; join same boot and monotonic intervals without causal promotion. Existing WhisperX dma_light lane only disables copy tracing, not SDMA, so do not treat as an engine isolation control.

Next: integrate actual GPU normal-operation probe implementation with runtime provenance and independently observed engine route, scope memory verification readback separately, stop on anomalies, no pressure escalation or case4 replay; independent recoverable hardware required for deliberately fault-provoking validation. Source-written seven tests, not executed. No kernel patch or hardware result in this cut.


## P0-M small single-lane GPU worker source

Added gfx803_memory_progress_gpu.py, separate from CPU-only matrix runner. Four actual HIP API lanes (resident compute, H2D, D2H, D2D), max 64 KiB and eight iterations, stable/renewed allocations, pageable/pinned host variants and blocking/nonblocking API request. Explicit interactive independent-hardware acknowledgement; no automatic replay or escalation. Setup, API return, host synchronization completion, verification readback and exact byte comparison separately recorded, plus boot/run/PID/runtime maps/env. Source-written seven more CPU tests; no execution. PyTorch operations do not identify engine route; host synchronize is not independent hardware writeback evidence, fsync perturbs timing, setup includes transfers even for resident compute. Actual SDMA/compute route verification, exact runtime library hashes, independent supervisor and host observer join remain open. No launch on display RX580, no case4, no kernel deployment. User will run only when coherent handoff ready.


## Integrated memory/host observations and runtime gate

Added offline gfx803_memory_progress_join.py: matching boot and overlapping contiguous host sample intervals, explicit wall-latency threshold, data mismatch and missing-stage flags; never infers DMA engine or causal dependency from correlation. Added gfx803_memory_runtime.py: three expected SHA256s, mapped device/inode verification and streamed file hashing; GPU worker now requires expected runtime manifest before import and verifies mapped identities after initialization (not a pre-init hardware safety proof). Added CPU-only observer subprocess supervisor with bounded wait and kill attempt; uninterruptible tasks and output storage can still block, timeout is not proof of GPU/host stall. Six tests written, not executed. No automatic GPU launch, no case4 replay. Actual engine trace, precursor baseline calibration, raw historical artifact ingestion and kernel patch series remain open.


## Historical journal / SMU discriminator

See [historical audit](GFX803_MEMORY_HISTORY_RCA_20261201.md). Actual retained journal scan, original fixture parser and GMC decoder reuse; EDC warning narrowed to SMU command response failure, not ECC or proven DMA failure. Exact response and PM reset propagation on deployed kernel remain open. No GPU execution; Python tests unexecuted.


## SMU7 return-path audit

See [SMU7 audit](GFX803_SMU7_DPM_RECOVERY_RCA_20261201.md). Upstream smu7_enable_dpm_tasks accumulates errors but returns zero; earlier result also overwritten by default-table setup. Outer bare-metal phase2/3 return gates already exist. EDC optional unsupported versus mandatory failure classification and unwind still open; diagnostic errno-only RFC, not a deployable recovery fix. No tests or hardware execution.


## Fan-control recovery discriminator

See [fan-control RCA](GFX803_POLARIS_FAN_RECOVERY_RCA_20261201.md). Operator reports full-speed fan during crashes versus roughly 80 C/40% normal load; timing unknown. Upstream fan-control flag can claim enabled on command failure, thermal start discards fan returns, Polaris fan-table fallback clears capability and returns zero. Separate valid fallback, thermal event, user control and masked SMU failure. Diagnostic-only errno RFC; no thermal settings changed, no GPU execution or case4 replay. Exact deployed source and acceptance remain open.


## Coordinated device state / historical fence origin

See [fence audit](GFX803_COORDINATED_DEVICE_STATE_RCA_20261201.md). 86 post-second-reset gfx timeouts with advancing software sequences; force_completion can synthesize advancement with error status. Fixed reset masks are requested scope, not fault status. Actual hardware completion and initiating mechanism remain unknown. Historical scan executed; no GPU operations.


## Writeback query identity

See [writeback audit](GFX803_WRITEBACK_RCA_20261201.md). Fixed KFD token 10 -> 100, explicit firmware write-ack request, ignored query errno; conditional late-write alias requires retirement/reuse evidence. Existing HIQ model extended, six tests unexecuted. No GPU launch.


P0 reproduction-first: see GFX803_REPRODUCTION_P0_20261202.md in docs. Strict versioned first-divergence audit and resident chain implemented in existing harness. Kernel RFC promotion frozen; tests written not executed; no GPU execution.
