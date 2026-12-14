# Nix RADV credit256 operational handoff — 14 December 2026

## RCA correction

The original Paper9 RCA recorded a repeatable pipeline-creation userspace SIGSEGV at RADV +0x192966, not a universal host Vulkan failure. The historical ELF was stripped; exact internal compiler function and causal mechanism remain unproved. Ordinary Steam rendering, DXVK/VKD3D workloads, and this integer compute pipeline need not exercise the same compiler paths. Successful host gaming and previous RADV 26.2.5 workload qualification are compatible with a particular pipeline crash. The extracted RADV plus host LLVM combination was not an audited full Nix dependency closure. Nix HIP isolation did not imply Vulkan isolation. Do not claim a proven LLVM ABI defect or that all CachyOS Vulkan is broken.

Today the coherent Nix Mesa 26.0.2/LLVM 21.1 closure passed pipeline creation, and independent CFFI lifetime and push-constant fixes resolved subsequent Python failures. The operator then reported credit256 physical execution PASS on the corrected core and LILA, with full table parity, original checkpoint and positive KWin progress. See [operator receipt](receipts/gfx803_nix_radv_credit256_operator_20261214.json). The earlier TopK post-fault experiment was on a different boot; retain it separately. No new physical retirement certificate, general release or claim that the historical compiler fault's cause was isolated.

## Execute the already-approved remaining sequence

Use the successful current Nix wrapper and exact 0a89656d core, 393f5c42 LILA, final matching host-preflight receipt and original prepared corpus from the accepted credit256 run. Use actual files and hashes, not the earlier 92608cd5 host receipt. Do not rebuild the unchanged accepted credit256 gate or rerun credit256 merely to reproduce evidence. Preserve its raw files, current lease and incident archives. No new approval round between these existing bounded stages; retain the existing per-run risk and acceptance checks. Stop on actual refusal, new fault, timeout, observer gap, source cap, or parity failure. No automatic retry or reboot. 

1. Generation: use the existing --generation-prepared and --generation-prepared-sha256, --generation-checkpoint and --generation-checkpoint-sha256 (actual credit_00000256.x369), --generation-prompt 3 322 292 1072, --generation-steps 32. Register with --prepare-display-plan and the current immutable ICD/driver/hash, then execute using the registered candidate/hash and existing residual-risk flag. Preserve display-generation-accepted.json, actual emitted token count, decoded output, history parity and timings. A refusal is not a successful generation.
2. Five-minute credit campaign: existing --credit-campaign-minutes 5, --credit-campaign-prior pointing to accepted credit256 directory, --credit-campaign-prior-sha256 of display-accepted.json, plus --credit-campaign-generation-prior and --credit-campaign-generation-prior-sha256 for the intervening generation. Use the actual prepared source's available absolute prefix bound, not an invented dataset size. Register then execute.
3. Ten and thirty minutes: each uses the immediately previous accepted campaign and its current lease. Require duration_completed=true, not just a source-limited checkpoint; do not wrap the source or silently call a short run a full duration. Report measured active and end-to-end transitions/s, fence latency, checkpoint and parity. The original >=900 token/s LILA contract is separate; do not relabel packed transitions as original tokens/s.
4. Preserve all raw receipts and update the existing T0–T6 and E2 roadmap. Do not merge divergent PRs or introduce unrelated implementation work as a run prerequisite.

## Schaka: proceed in parallel, CPU-only

The existing locked bootstrap devShell already provides skopeo, jq, Python, git and Cachix. No floating nixpkgs shell or host ROCm needed. From a clean compatibility graph worktree:

    nix develop .#gfx803-oci-build

Inside that shell use the existing reviewed-delivery resolver, original imported candidate.json and clean exact reviewed fork 31606972555846a3d5ba15fc4abcc1d01cb09ef7. Docker Buildx must be available separately on the host; inspect its actual availability. Follow [reviewed delivery](GFX803_SCHAKA_TOPK_SCOPED_DELIVERY_20261214.md) for resolve, build and compose. The original TopK same-boot scope was tied to a different incident and boot; do not replay it. For reviewed-wheel qualification reuse the existing ordinary display candidate path if the current lease is independently eligible and bind the reviewed wheel, original ROCm/HSA root and exact pinned LILA TopK observer checkout; if refused, reconcile the actual current incident rather than force it or restart. No unpatched GPU replay. Package and explicitly publish only after the five eligible reviewed cases pass. All nine matched timings and clean-client restoration remain separate evidence. No claim of compilation or publication from the CPU unit tests.

Standing rule: native GPU, coherent userspace closures, no host driver fallback, no routine restart. Restart only when genuinely unrecoverable by available safe means.
