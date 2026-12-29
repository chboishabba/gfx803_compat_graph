# Schaka reuse-first delivery — 15 December 2026

Distribute Schaka's already-built coherent ROCm 10.1 SDK and Python runtime with our reviewed wheel, not rebuild all 32 source repositories. Independent native derivations and launcher remain retained for selective future builds. Preserve the operator checkpoint at /var/tmp/gfx803_native_sources_checkpoint.json (reported 5/32; not independently observed). No requirement to continue full acquisition. This change does not stop a local process.

## Exact candidate already published

- Schaka [PR #8](https://github.com/Schaka/rocm-gfx803/pull/8) reviewed head: 31606972555846a3d5ba15fc4abcc1d01cb09ef7
- Wheel: `/nix/store/7grg5pwifpm8a9vh3ssr61r4z8pcn0i3-torch-2.14.0+gitd70fd61-cp312-cp312-linux_x86_64.whl`
- Overlay: `/nix/store/prj453g5jjbhwy2lhs082llf83y82i6p-gfx803-schaka101-torch-candidate-overlay`
- Wheel SHA-256: d48d38fd700f813b2f3ec74a4ad31b8b985f4fb43f1760dfe7d664ede2560a41
- HIP member SHA-256: f91ca4e1687c39e410ba9f61dd19d90e48493d84387fc6471c48ad5b200330c0
- Embedded build receipt SHA-256: 43195a29daa274a0fb8b4f932790101c27c9c0c84cba380e8a915b3f19ecd2eb

Publication and tests are operator-reported; actual independent cache restoration is unpaid. No stock ROCm replacement, new source pin, GPU activation or release promotion.

## Independent clean client — original restore owner

On a genuinely independent client with the existing cache key trusted and neither published root already present:

```sh
nix run .#gfx803-schaka-reviewed-restore -- --output /var/tmp/gfx803-reviewed-restore
```

If a bounded copy attempt times out, use the same command with `--resume` and unchanged output path. The existing runner records root absence, store identity, attempt logs, exact wheel/embedded receipt/overlay identity, recursive closure and CPU import. It does not itself certify independent-client provenance. No cache key bypass, live link switch, GPU or source build. The flake wrapper requires only Nix and Python, though normal flake/Nixpkgs tooling may still need substitution. The published binary closure itself may be large. No Nix evaluation or actual restore was run here.

After successful restore the exact consumer entry point is `/nix/store/prj453g5jjbhwy2lhs082llf83y82i6p-gfx803-schaka101-torch-candidate-overlay/bin/gfx803-schaka101-python`. SDK is the same overlay's `rocm/core-10.1` and original Python root is `original-venv`; restore verifies those links against the embedded receipt. Use only within existing eligible execution scope. No unrestricted lease or GPU admission.

## Schaka review — local evidence brief, not posted

[Maintainer's remaining request](https://github.com/Schaka/rocm-gfx803/pull/8#issuecomment-7704046836) specifically names cases 0, 1, 4, 5 on final 10.1 image/wheel. All four are present in the follow-up receipt. Reviewed source has the architecture helper, include, marker driver and patch -p1. The pinned Dockerfile contains ONE direct invocation of the TopK driver; the prior assertion of two literal calls was inaccurate. No additional Dockerfile change is proposed without establishing a missing reachable build route. Blob identities: patch 1b92f9a5edf1166a345ce8ef80b2f4ea8147de25, driver c6bcbcfd8012377ab3ef391488d4d817d068c3fb, Dockerfile 3ff9f6eb5a23a042c08b624cba1eaa3e356ca259.

| Case | Shape | k | dtype | Median ms | Min ms | Values / indices |
|---|---|---:|---|---:|---:|---|
| 0 | 2x4 | 2 | float32 | 0.0816 | 0.0565 | pass / pass |
| 1 | 2048x64 | 8 | float32 | 0.1197 | 0.1166 | pass / pass |
| 4 | 32x151936 | 50 | float32 | 5.6047 | 5.3109 | pass / pass |
| 5 | 32x151936 | 50 | float16 | 3.2123 | 3.1221 | pass / pass |

Five warmups, 50 timed iterations, ordered CPU FP32-widened values plus gathered/distinct indices. Reported on exact reviewed wheel with Nix-imported 10.1 runtime, not a new Docker-image run. [Follow-up CSV](receipts/gfx803_topk_reviewed_followup_20261215/patched-followup.csv), [operator receipt](receipts/gfx803_topk_reviewed_followup_20261215/operator.json), [combined CSV](receipts/gfx803_topk_reviewed_followup_20261215/combined-reviewed.csv). Earlier five cases used ten warmups and same-dtype multiset correctness. All nine reviewed case IDs reported passed across distinct protocols. Case 5 historical unpatched median 3.7567 ms; December unpatched case 5 faulted and has no valid timing. No matched nine-case A/B or valid historical baselines for cases 0, 1, 4. Do not imply full requested matched benchmark or blanket regression bound. Original plan/accepted JSON bytes not independently retrieved. No rerun or upstream communication authorized.

Remaining P0: actual independent clean-client restore, retain original raw evidence where available, resolve original compatibility failures on selected runtime, practical scoped recovery under existing admission, and maintainer acceptance. Native rebuild only on concrete need; speculative physical teardown remains frozen.
