# Native composition and original workload convergence — 10 December 2026

Execution priority: A1–A4 native qualification and E2 original workload acceptance. Retain the 19-deliverable P0 ledger and all containment/physical release gates; freeze further speculative PM/restore patches outside ordered profiles. Do not deploy a compile-only profile or retry a faulted GPU. No CI, installation, GPU execution or same-boot admission is authorized by this handoff.

## Frozen build scope

At e4d780520b57fa30b30297e5420c889ceac3ad64 the ordered manifest is a252dc589f13c24a93cd1d061ff3e4e3498b468d. Existing independent reference composition receipts cover DRM 31 patches / 208 hunks, joined Linux 30 / 304, ROCr 15 / 308. These are not a combined Linux stack and are not actual-donor acceptance. Preserve all three ordered lists; no extra excluded PM candidate is added. Earlier operator build (54e1c0d3, CachyOS 7.3.0-2) is historical, not the current 7.3.7 incident donor or a source-to-binary receipt for a new build. No exact target Linux or ROCr full donor is available in the assistant runtime.

## First operator execution: joined Linux object build, CPU only

Use the existing scripts/gfx803_native_qualification_build.py at the frozen pin or a descendant with identical manifest and builder. Supply actual complete pristine target donor and matching kernel config; do not assume the historical /var/tmp/linux_v73_donor/cachyos-7.3.0-2 is the desired current donor. Set LINUX_SOURCE and KERNEL_CONFIG to the verified local absolute paths. Use a fresh output directory on local storage; never move the staged source or build tree after qualification begins. No sudo.

```bash
python3 scripts/gfx803_native_qualification_build.py \
  --linux-only --objects-only \
  --linux-source "$LINUX_SOURCE" --kernel-config "$KERNEL_CONFIG" \
  --out "/var/tmp/gfx803_joined_objects_$(date +%Y%m%d_%H%M%S)" \
  --jobs 2 --phase-timeout 90
```

Return native-build-receipt.json, any failed phase log, donor identity and current kernel release. Capture actual source/config/compiler identity; a successful stage is not a native build and a successful object phase is not linkage. Keep the exact output directory intact. If the prerequisites are absent, report that rather than substitute upstream headers. Continue separate DRM object/link and ROCr compile qualifications after real inputs are available; existing isolated DRM linker supports bounded independent continuation attempts. The joined builder has no object-to-link continuation interface yet; do not claim resumable joined linkage or overwrite earlier object evidence. No further candidate additions until the first actual-donor result is reviewed.

## Original workload target, not an alternative benchmark

LeechTransformer PR #7 head ec5c9037f7150fbb7be63a0ff37ee260d6f19a9c: existing scripts/run_x369_step8_queue_transition.py prepare preserves the original registered step-8 checkpoint, generates uninterrupted/split specs and materializes the literal CPU banks, with zero GPU children in the plan. Keep its existing prepared artifacts if already available; do not recreate the original workload or overwrite receipts. Earlier Gate F entrypoint scripts/run_x369_gate_f_cold_acceptance.sh at that head (blob 8c64ee3ad54ea729459badc0d2664d40636f7572) explicitly has a host-only phase; it fixes B64, tile16, parallel2, factored_bmm, 8 updates, 900 tok/s minimum and 90-second child timeout. Its legacy core and observer pins are not interchangeable with the newer step-8 continuation pins. Use each workload's own source and runtime identities.

No GPU-bearing command is requested now. Admission needs current source/binary identity, independently established healthy boot, existing cold-boot gate, exact selected stack and explicit review. No same-boot fault recovery, risk flag, reset or unsafe replay. Preserve original Fourier/RADV correctness and precision, LILA residency and exact split/resume equivalence; do not substitute a different numerical route or a synthetic throughput test. The original first-cause uncertainty and physical retirement requirements remain open; successful native object build does not discharge them.

## Acceptance ordering

Actual donor stage -> changed-object compile -> linked native kernel and ROCr artifacts -> relevant native regressions and identity review -> existing workload host readiness -> independently admitted original workload qualification. Stop at first missing prerequisite or failure and retain the receipt. No new abstract model required for this execution step.
