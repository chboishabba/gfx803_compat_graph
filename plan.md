# Plan

## Milestone 1 — establish the exact PyTorch candidate

- Validate `patches/pytorch/gfx803-disable-warptopk.patch` against the pinned
  ROCm/PyTorch `d70fd61` source.
- Build a separate gfx803 wheel with that patch and Schaka's explicit
  `TENSOR_TOPK_OPT_LEVEL=-O0` TensorTopK compiler setting.
- Keep the imported, relocated ROCm 10.1 candidate unchanged as the control.

## Milestone 2 — prove the local operator repair

- Run the authentic C2 `[2,4]`, `k=2` probe plus values/indices/NaN/tie
  semantics against CPU.
- Capture the selected kernel and dmesg/KFD result; reject any fault.

## Milestone 3 — admit only the scoped workload

- Run C2 forward and backward parity, one AdamW update, and the bounded
  20-step trajectory.
- Review runtime linkage and retained receipts before accepting a Cachix
  candidate.  Do not extrapolate to unrestricted training.

## 29 November — authoritative recovery next cut

See [unified recovery roadmap](docs/GFX803_UNIFIED_RECOVERY_ROADMAP_20261129.md). Case 4 frozen, offline only. Cross-incident matrix and reset-generation admission model source written; tests pending. Exact incident ELF 219 indexed/211 decoded/8 unknown; 10 sort-family members; historical dispatch and recovery remain open. This supersedes earlier plans to repeat case 4; numerical and operator qualification remain separate.


## 30 November — reconciled trigger/recovery dependency

See the [unified roadmap](docs/GFX803_UNIFIED_RECOVERY_ROADMAP_20261129.md) and [phase/deliverables ledger](docs/GFX803_PHASE_DELIVERABLES_RECONCILIATION_20261114.md). Source correction, deterministic CPU fault injection and exact-target kernel build do not require reliable reproduction of the original crash. Original-trigger causal attribution is parallel P0, offline-only on this host; representative actual fault and fresh post-reset compute/graphics are required for physical acceptance on independent recoverable hardware. Original case4 remains frozen. Existing models are source-written, integrated kernel correction and verification pending. Three isolated RFCs are not production-ready. This section supersedes prior arming/replay guidance.


## 30 November — P0-H host-progress lane

See [host progress, scheduling and completion attribution](docs/GFX803_HOST_PROGRESS_P0_20261130.md). Host CPU saturation, per-thread starvation, CPU preemption latency, kernel lock waits, IRQ/workqueue completion, memory reclaim and I/O/NFS pressure are not comprehensively excluded. Emergency TTY usability bounds persistent total host lockup only; GPU queue preemption failure is not CPU preemption evidence. H0–H7 deliverables and falsifiers are authoritative in the linked working document. Reuse existing CPU hotspot, WhisperX pressure-control and durable heartbeat infrastructure. Extend causal state with CPU progress C, lock dependencies L and interrupt/completion progress I. Parallel P0 lane, not a prerequisite for independent kernel error-handling fixes. No reliable original crash reproduction prerequisite for implementation; case4 frozen. Raw telemetry not reopened; no tests or new capture executed.
