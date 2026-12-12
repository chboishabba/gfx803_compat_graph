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

## Operator-reported joined build result and linkage continuation — 12 December 2026

Operator reports local checkout /mnt/truenas/comet-net/gfx803_compat_graph_e8c9f45a based on 700f62cf, donor /var/tmp/linux_v73_donor/cachyos-7.3.0-2, successful 30/30 patch staging and 28/28 build phases including 26/26 objects (13 AMDGPU, 10 AMDKFD, one Polaris BACO, two IOMMU). Preserved prior /var/tmp/gfx803_joined_objects_20261210_212742/native-build-receipt.json; reported full tree SHA-256 88b8a2ed52e7404d886e55e494623f97b97b7a5a3b959b142d571d795c280bf4, 96049 files. Scope objects-only, no linkage, KUnit, ROCr build, deployment, GPU execution, physical acceptance or same-boot admission. Raw receipt and six locally edited files are not available in assistant runtime; the remote PR head before this round was still 700f62cf, so the reported fixes are not yet reconciled into the remote ordered patch bytes. Keep local modifications and export exact diff and raw receipt. This is operator-reported evidence for the stated donor, not verified deployed source identity.

New [joined qualification link continuation](../scripts/gfx803_joined_qualification_link.py) (8f9aa3f6dd887e90fe7c6e35634bc6e2be6b4bec; blob c44e043a7d20e3cacf580222b1e4224c7b874eeb) reuses original stage and build directories and existing continuity helpers. Before and after the build it checks the original receipt, profile, ordered local patch hashes, complete stage identity, config, passed phase logs and original absolute build paths, all targeted ELF object hashes and the three object inventories. It records linked ELF artifacts and fresh attempt receipts separately. On timeout or changed object hashes do not overwrite original evidence; legitimate regenerated objects need separately recorded qualification, not acceptance as unchanged. Local Python syntax check and 10/10 filesystem-backed validator fixture tests with stubbed imported helpers passed; no actual make/link or donor replay in assistant runtime. Use the local modified checkout, not a clean remote checkout that lacks the operator's fixes. Preserve existing build tree and compiler environment; no installation, reboot or GPU access.

```bash
python3 scripts/gfx803_joined_qualification_link.py \
  --prior /var/tmp/gfx803_joined_objects_20261210_212742 \
  --out "/var/tmp/gfx803_joined_link_$(date +%Y%m%d_%H%M%S)" \
  --jobs 2 --phase-timeout 90
```

No promotion of profiles or safety claims. Next actual evidence: link receipt and any failure log, exact local patch/build-runner diff and raw original build receipt. Original workload recovery remains dependent on native and runtime qualification rather than new PM research.

## Joined linkage result and independent ROCr build — 12 December 2026

The [operator-reported linked receipt](receipts/gfx803_joined_operator_linkage_20261212.json) (d52c83d7f46bb6683968587d5806e4a9ff0319b3) records 26/26 unchanged objects, vmlinux and amdgpu.ko hashes, original receipt binding and effective config. The 3600 s module phase timeout was recovered with the existing in-place continuation at 7200 s; both phases passed in the final attempt. Do not rebuild or relocate the successful Linux output. This closes the reported joined native linkage sub-deliverable for CachyOS 7.3.0-2 with six local fixes. Raw original and link receipts and the 235-line local diff remain unavailable here (file:// workstation paths are not uploaded files); upstream reconciliation and exact deployed-source equivalence remain open.

The independent [ROCr qualification build runner](../scripts/gfx803_rocr_qualification_build.py) (4194aa690df73a2fa4cc184cf1b7398365fce45b, blob cd7e08202ffd00cdf8941337dbdd992a37f0e992) reuses the existing ordered staging and build helpers, without making a Linux copy or invoking Kbuild. It builds hsakmt and hsa-runtime64, checks the CMake cache and complete staged source identity and records archive/ELF artifact digests; no install or GPU use. Local syntax check and four fixture tests passed (real minimal CMake targets using stubbed stage/receipt helpers, plus malformed archive, absent library and external symlink rejection; 0.706 s). Actual ROCr donor and compiler configuration not available here; this is not ROCr build evidence.

Use the existing modified local checkout, the actual Schaka prerequisite-applied ROCr donor and its matching compiler/dependency CMake arguments. Fetch only the new runner without discarding local edits. Do not apply the Schaka prerequisites twice or introduce the excluded EOP retry/proceed or queue-size cap. Example:
```bash
python3 scripts/gfx803_rocr_qualification_build.py \
  --rocr-source "$ROCR_SOURCE" \
  --out "/var/tmp/gfx803_rocr_qual_$(date +%Y%m%d_%H%M%S)" \
  --jobs 6 --phase-timeout 7200
```
Add required donor-specific --rocr-cmake-arg values from the existing build environment, not guessed defaults. Return the receipt and failing phase log if any. No GPU-bearing run, deployment, same-boot admission or native recovery claim. Original workload host readiness and applicable native regressions next; no further speculative PM patching.

## Reported native ROCr build passed — 12 December 2026

[Operator-reported ROCr receipt](receipts/gfx803_rocr_operator_native_build_20261212.json) (6ae17a7994f6a133e6d997cfe46f83bfdc400f28) records 15/15 staged patches, native hsakmt archive and hsa-runtime64 ELF linkage, 2.820 s configure and 44.036 s build, verified 775-file staged tree. This and the previous 26/26 unchanged joined Linux objects and linked artifacts complete reported compilation/linkage for the actual local donor variants; not installation, runtime ABI/functional acceptance or original deployed source equivalence. Four ROCr context repairs and five Linux patch edits are not yet on the remote ordered series. Preserve both build directories and the local changes; no repeat build of either unchanged variant.

The supplied pasted Linux diff is malformed (237 extracted lines versus reported 235; git apply --stat rejects at line 33; multiple hunk counts disagree). Three unambiguous single-site edits were reconstructed against original remote blobs and verified against the supplied seven-hex postimage prefixes: builder 3de14cf9c9a282668dac5f4e74ca62d5208def09, integrated KFD patch f3a52b59bd5e660f05b67f38d4be415cc3846a46, process-release patch 946735fb06218e78d98560d6ce335cc91a64e3a9. Only the independent Kbuild target mapping is committed to the branch (15faddd404d1cad9779aac21e307b43c2c56cad0); keep the Linux patch set together pending exact original files/diff. The four ROCr fixes are described but not attached. Request original binary diff as an actual uploaded file (or exact local commit) for both patch sets, plus raw build/link/ROCr receipts. Do not force apply or recreate truncated context. The existing remote reference acceptance applies only to the earlier patch bytes, not the new local variant.

Next work proceeds on two independent CPU-only lanes: (1) applicable native regression receipts, using the existing separate SMP DMA-BUF KUnit guest procedure on the previously staged DRM profile, retaining scope and raw KTAP; it does not test the joined AMDGPU/KFD profile; (2) original workload host-only preparation on LeechTransformer PR #7 ec5c9037f7150fbb7be63a0ff37ee260d6f19a9c, with the exact original registered spec, old checkout, step-8 parent run and core checkout. Use the existing prepare command in scripts/run_x369_step8_queue_transition.py and preserve any existing valid plan. Its prepare phase materializes CPU banks and preserves the original checkpoint, not a GPU execution. No actual workload run or setup-only GPU child is requested. Before any GPU use, independent runtime admission and reviewed deployment scope remain required; no override of admission gates or implied physical retirement. No new kernel patch or speculative PM work.

## Reconciled native sources, SMP regression and preserved original plan — 12 December 2026

Operator reconciliation commit 89fb2d96a1f7866a6de38eb7aa35be0d66c2d3e0 is one commit ahead, zero behind previous PR #7 head 830d46c5. GitHub compare independently confirmed exactly five Linux and four ROCr patch files changed; all five Linux postimage prefixes match earlier reported diff, the independently reconciled builder blob is 3de14cf9c9a282668dac5f4e74ca62d5208def09, and the ordered manifest remains a252dc589f13c24a93cd1d061ff3e4e3498b468d. Fast-forwarded the existing draft PR branch to the reconciliation commit without force or merge to master; branch comparison verified identical. This reconciles the source variants reported built locally, not an independent donor build or verification of the raw receipt's per-patch hashes. No repeat reference or actual build requested absent changed inputs.

[Operator regression and preparation report](receipts/gfx803_operator_smp_and_lila_preparation_20261212.json) (510cc9dae3b285396a3ef8900d06aa4fe8091edf): separate historical DRM 54e1c0d3 source, SMP minimal guest, dma-buf-fence 13 executed passes, zero skips/failures/crashes, includes race and array-poll cases. This closes the reported full-suite SMP regression at that historical source/config scope, not all joined profile native regressions or current DRM qualification. Original LILA prepared directory step8_bank_snap_ec5c9037_bfb15a46 verified intact by operator, GPU children zero; no recreation. Raw KTAP/config/plan and native receipts not retrieved.

Current LeechTransformer PR #7 remains ec5c9037f7150fbb7be63a0ff37ee260d6f19a9c. Its existing run_x369_step8_queue_transition.py run command is expressly setup-only: one admitted child, 90 s timeout, zero Vulkan submissions/dispatches, no learning or checkpoint promotion. It requires existing complete current-boot lease with cold-boot receipt, no failed boot, independent passive observer and explicit residual GPU risk acknowledgement. Do not interpret preserved prepare or compile-only driver linkage as satisfying this gate. Next operator evidence is read-only current boot/lease status and actual installed kernel/runtime identities; compare to intended workload pins and report any blocked lease without mutating it. Do not ask operator to reinstall qualification artifacts or invoke admission overrides. The setup-only diagnostic, if independently admitted and separately authorized, precedes training continuation; original E2 remains open. Native joined regressions and exact tested source/binary provenance are still required for qualifying the compiled candidate itself. No physical release/readmission claim, no new kernel patch or speculative PM work.
