# P0-H — host progress, scheduling and completion attribution (30 November 2026)

Status: OPEN. Parallel to original-trigger attribution and kernel recovery correction. No destructive workload, trace activation, driver reset or deployment on the sole display GPU. Reliable original trigger is not a prerequisite for source fixes or CPU fault injection.

## Evidence boundary

March 25 records concurrent NFS stalls; March 30 records active host waits near copies and a summary-only blocking-lane success. November records failed GPU queue preemption, not a measurement of CPU preemption latency. Emergency TTY usability excludes persistent total host failure at the observed time only. It does not exclude transient host stalls before the first GPU timeout. Both November 29 controls passed; neither reproduces the crash. ROCprof altered queue placement and scheduling conditions. No comprehensive incident-time CPU, IRQ, workqueue, lock or pressure timeline has been acquired. Raw TrueNAS artifacts remain to be inspected.

## State and causal geometry

S=(W,M,Q,F,H,R,C,L,I), extending workload, memory, GPU queue, fences, hardware and runtime with CPU scheduling/execution C, lock/wait dependencies L, interrupt/completion progress I. Include CPU frequency/thermal throttling, affinity/cpuset/cgroup quota, scheduler policy/kernel config and BORE versus other scheduler configuration as covariates, not presumed causes. Distinguish CPU preemption from GPU queue preemption. Distinguish host wait on an unsignaled fence from host failure to service an already completed fence.

| Gate | Deliverable / falsifier | Status |
|---|---|---|
| H0 provenance | Recover original journal, heartbeat, profiler/API logs and available CPU/NFS telemetry; boot ID, clocks, source hashes, gaps, uncertainty, no cross-boot join | OPEN |
| H1 CPU progress | Per-core deltas, runnable/blocked state, CPU PSI, affinity/quota, schedstat and wake-to-run latency for relevant TIDs; overall idle CPU does not refute targeted starvation | OPEN |
| H2 kernel waits | Identify actual task wait/lock owner, waiter and dependency chain; separate runnable delay, sleeping, busy poll, reclaim, I/O/NFS, MMU notifier and reset-domain locks | OPEN |
| H3 interrupt progress | IRQ/softirq counters by CPU, expected device interrupt and handler/workqueue delivery; counters alone do not establish latency or fence completion | OPEN |
| H4 resource pressure | Memory/I/O PSI, vmstat reclaim/compaction, blocked tasks, NFS/local storage and allocation history; local capture independent of NFS | OPEN |
| H5 GPU/host discrimination | Join submitted packet, device read pointer or completion/writeback when existing evidence supports it, IRQ, fence signal, waiter wake/run; preserve unavailable observations | OPEN |
| H6 controls | CPU-only synthetic traces: global pause, one-thread starvation, lock cycle, delayed IRQ, device nonprogress, collector I/O stall, ambiguous overlap; missing data must not certify exclusion | planned |
| H7 acceptance | Matched capture windows, event identity and interval uncertainty, explicit supported/refuted/unobserved/ambiguous verdict per hypothesis, no single-cause promotion | planned |

## Reuse and implementation order

- scripts/watch-host-cpu-hotspots.sh already samples ps CPU hotspots; its process %CPU is not interval per-core or wake-to-run evidence. Retain and supplement, do not replace without need.
- scripts/whisperx_rca_harness.py already records requested/resolved pressure controls. Recover existing matrix logs before designing new controls.
- scripts/gfx803_one_shot_repro_capture.py has a two-second monotonic heartbeat and boot ID, per-line durable capture. Its fsync and parent-loop scheduling can themselves stall; heartbeat absence is not evidence of host lockup. Reuse format and offline readers only; do not arm launcher.
- scripts/gfx803_durable_stream.py provides fsynced stream capture, not timing proof. Separate sampling from persistence; local bounded output, record dropped samples and observer effects.
- Reuse gfx803_reset_wave_chronology.py, gfx803_incident_join.py and gfx803_kfd_event_correlation.py for existing-event joins. Add host-progress evidence adapters with monotonic intervals and explicit clock alignment/error bounds. Never order overlapping uncertain intervals as definite causal sequence.
- First inventory retained artifacts; next implement CPU-only passive sampler and replay/negative-control fixtures; then check baseline overhead and capture availability without HIP/GPU operations. Scheduler, IRQ and lock instrumentation remains a separately reviewed independent-host proposal, not authorized activation. No CI; user runs locally when cohesive handoff ready.

## Decision rule

A runnable worker delayed while hardware needs that worker supports starvation only with a scoped causal dependency; CPU busy alone is correlation. A completed device writeback with delayed host signal supports completion-path latency, subject to identity and ordering. Confirmed absence of device progress despite relevant host service supports device nonprogress, but does not distinguish firmware from GPUVM or hardware. Missing intervals, unknown clocks, blocked collector, concurrent failures or absent device observations remain ambiguous. First reported timeout is not necessarily first stalled subsystem.

Keep kernel correction P0.4/P0.5/P0.8 moving independently. Host-progress evidence may reprioritize causal hypotheses but does not invalidate independently established error-handling defects. Physical recovery acceptance and original-crash elimination remain distinct. No new telemetry or tests executed in this documentation cut.


## P0-H passive collector initial implementation

Added scripts/gfx803_host_progress.py and gfx803_host_progress_join.py plus seven CPU-only tests. Bounded procfs sampling of CPU/PSI/VM/IRQ/softirq and explicit TIDs, boot and clock anchors, bounded separate writer queue and drop counts. Offline join computes counter deltas only across contiguous same-boot samples, rejects counter resets and TID reuse, reuses incident digest. No causal verdict from counters. Writer drain/fsync can still block on I/O; use local storage, not NFS. H0 raw artifacts, PSI/IRQ delta decoding, scoped dependency events and clock alignment, H6 richer synthetic controls, overhead validation and all execution remain outstanding. No GPU or trace access. No host handoff yet. Kernel correction lane unchanged.


## P0-H counter and scoped event join

Extended existing collector with bracketed realtime/monotonic anchor; extended join with PSI cumulative microsecond deltas, vmstat deltas and IRQ/softirq per-CPU count deltas keyed by IRQ label and CPU identity. Added offline supplied-event discrimination for worker dependency, lock wait, device writeback/host completion and device nonprogress with verified host service; requires matching boot/device/dependency and explicitly monotonic intervals. Overlapping intervals are not directional causal proof; nonoverlap remains ambiguous. Clock conversion from raw historical logs and authenticated source event adapters remain open. Thirteen new regression tests written, not executed. Collector persistence may still block; no host handoff. Case4 frozen, no GPU access or trace activation.


## P0-H historical adapters and passive runner

Added gfx803_host_progress_history.py, eight regression cases and run_gfx803_host_progress.sh. Journal JSON export preserves boot and receive timestamp separately from unknown actual occurrence; heartbeat requires original preflight boot identity. Conditional bracketed wall alignment rejects inconsistent offsets, cross-boot and extrapolation; cannot certify absence of unobserved clock steps. Offline join records malformed lines and capture footer status, never turns journal receive time into causal event time. Runner performs host-progress unit tests before passive capture and offline report; new local directory only. No execution yet; persistence blocking, full provenance and actual raw artifact join remain open. Case4 frozen; kernel correction separate.


## P0-M memory transaction progress

See [working document](GFX803_MEMORY_PROGRESS_P0_20261201.md). Bounded CPU copy control and offline operation lifecycle join implemented; nine-lane matrix, GPU lanes declarative only. Seven tests written, not executed. Memory transaction hypothesis remains unproven; no SDMA attribution from copy API names. Case4 frozen, kernel correction independent.


## Integrated memory/host observations and runtime gate

Added offline gfx803_memory_progress_join.py: matching boot and overlapping contiguous host sample intervals, explicit wall-latency threshold, data mismatch and missing-stage flags; never infers DMA engine or causal dependency from correlation. Added gfx803_memory_runtime.py: three expected SHA256s, mapped device/inode verification and streamed file hashing; GPU worker now requires expected runtime manifest before import and verifies mapped identities after initialization (not a pre-init hardware safety proof). Added CPU-only observer subprocess supervisor with bounded wait and kill attempt; uninterruptible tasks and output storage can still block, timeout is not proof of GPU/host stall. Six tests written, not executed. No automatic GPU launch, no case4 replay. Actual engine trace, precursor baseline calibration, raw historical artifact ingestion and kernel patch series remain open.


## Historical journal / SMU discriminator

See [historical audit](GFX803_MEMORY_HISTORY_RCA_20261201.md). Actual retained journal scan, original fixture parser and GMC decoder reuse; EDC warning narrowed to SMU command response failure, not ECC or proven DMA failure. Exact response and PM reset propagation on deployed kernel remain open. No GPU execution; Python tests unexecuted.
