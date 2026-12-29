# Schaka PR #8 — display-active qualification handoff (14 December 2026)

The upstream change at 31606972555846a3d5ba15fc4abcc1d01cb09ef7 is implemented.
The November wheel 0968548982ba69858d2dfe4ec0090ef1ce41ed610f0f9b3b9f38aebe0f0319eb
predates the review changes; matching that SHA is not proof of the reviewed build.
The adapter verifies the wheel's actual HIP member against the installed library
and the mapped HIP and HSA libraries. It does not claim source provenance from
a wheel hash. A reviewed build still needs its original build receipt tying
PyTorch pin, review patch/driver, wheel and linked binary identities together.

Reuse the LILA lease, independent observer, DisplayProgress, bounded wait,
cleanup and parent-observed exit from chboishabba/LeechTransformer at
fcaea1964e67754b61b6cc3953021cac4db744f8. No new lease, no headless override,
no change to the November runner's recoverable-host policy. No test of known
fault IDs 0,1,4 on the display adapter, even on a different candidate wheel.
Only IDs 2,3,5,6,7,8, historically completed controls on the old unpatched
arm, are eligible for a *new* bounded qualification; this is not evidence
that they already passed on the current wheel. A quiet journal is not scanout
or retirement proof. Positive KWin graphics activity before/during/after,
live independent observer, exact current boot lease, and observed child
return are mandatory. Unsupported KWin counters, idle desktop, stale lease,
runtime mismatch or incomplete observer refuse acceptance. No auto retries.

## CPU preparation

Use a clean detached LILA checkout at the exact owner head above. Run on the
normal workstation, not CI; use a new output path for each attempt.

    python3 -m unittest discover -s tests -p 'test_gfx803_topk*py' -v

Set LILA to the exact clean checkout; HSA to the actual selected
libhsa-runtime64.so file (not a guessed path); PY to the exact Nix wrapper;
WHEEL to the exact wheel file (the pinned store output may itself be a file). These paths are operator
inputs, not defaults. No GPU work in prepare.

    "$PY" scripts/gfx803_topk_display_qualification.py prepare \
      --lila-root "$LILA" --hsa-lib "$HSA" --arm candidate --wheel "$WHEEL" \
      --plan /absolute/new-candidate-plan.json

The default six cases use 10 warmups and 50 measured iterations, matching
the retained November run. To screen one control first add --cases 3.
Inspect the plan, including original-wheel vs unverified-other scope, and
return its SHA and CPU test output before any execution. Use the same fixed
scope and an exact unpatched wrapper with --arm control (omit --wheel) for
the paired arm. Control label alone is not evidence of unpatched source.

## Reviewed operator execution

Only after CPU review and scoped risk acceptance, using the same wrapper:

    "$PY" scripts/gfx803_topk_display_qualification.py execute \
      --plan /absolute/new-candidate-plan.json --plan-sha256 EXACT_PRINTED_SHA \
      --output /absolute/new-candidate-results

One independent monitored session; each case a separate lease-armed child.
Stop on any refused case, timeout, mismatch, incomplete monitoring or lease
failure; retain diagnostics and observed.csv. accepted.json exists only on
completed scoped observation. Do not clear a blocked lease, retry a fault,
restart KDE, or reboot merely for CPU preparation. The output CSV contains
only the accepted observed subset; all omitted known-fault cases stay
unmeasured, not pass. A complete Schaka comparison still needs exact
reviewed-wheel provenance, matched control measurements and explicit
disposition of the three fault cases on genuinely recoverable hardware.
Keep existing original CSVs and report any incomplete scope upstream.
No release promotion or physical retirement claim.

Current adapter and tests are newly authored; host execution not asserted.

## Offline paired comparison

Prepare each arm immediately before its execution: the plan binds the current
lease hash, so preparing the control before the candidate runs will stale it.
Use the same boot, case set, HSA binary, environment and timing parameters.

    python3 scripts/gfx803_topk_display_compare.py \
      --control /absolute/new-control-results \
      --candidate /absolute/new-candidate-results \
      --out /absolute/new-comparison.json

This reads accepted receipts and CSV hashes, rejects mismatched runtime and
identical Torch binary comparisons, retains both registrations, reports each
case's timing ratio and >10% regression, and leaves missing/withheld rows
explicitly incomplete. It is not a source-build or full nine-case acceptance
certificate. Verify both source build receipts separately before upstream
promotion; loader path differences are retained for review rather than
silently treated as equivalent.

The observer uses the existing LILA-pinned collector commit 0d320de39ff19073bfd14c0de2fe3bf878b74c3d. Its collector blob is identical to the December recovery head. Large wheel verification occurs at preparation and session entry, not within every case deadline; the actual selected/mapped runtime files remain checked on every case. The output copies the exact plan and retains per-case diagnostic and desktop observation hashes for the offline comparison.

## 14 December — operator permission refusal

Operator reports 16/16 CPU tests passed at e76a9061, followed by a CPU-only
prepare refusal: KWin fdinfo permission denied for the active user. No GPU
work, lease change or system mutation reported. Raw local logs not retrieved.
Reuse the [pinned LILA restricted KWin reader](https://github.com/chboishabba/LeechTransformer/blob/fcaea1964e67754b61b6cc3953021cac4db744f8/docs/X369_KWIN_COUNTER_PERMISSION_20261214.md).
Review and install its root-owned fixed helper, authenticate sudo in the
operator terminal, and keep the workload and lease unprivileged. No chmod,
setcap, service restart or sudoers changes. Existing DRM gfx counter and
positive progress requirements remain; if the kernel does not export the
counter, preparation still refuses. Prepare a fresh plan at the new pin.
New helper integration tests written, not yet executed on host.

## Operator candidate result (14 December)

[Operator-reported candidate acceptance](receipts/gfx803_topk_display_candidate_operator_20261214.json): exit 0, six of six registered controls correct, independent host observation complete, no reported fault lines, KWin graphics progress during and after each case. Original November wheel only; raw plan/CSV/acceptance and observer files are not yet independently retrieved. The retained November unpatched timings give a descriptive cross-date comparison only: all six differences are below +10%, but this is not the matched same-boot A/B receipt. Keep the exact 88093814 execution worktree and fcaea196 LILA pin for control preparation, so the sealed sources remain identical. Use the original venv linked by the existing immutable Nix overlay (original-venv/bin/python), with the exact candidate plan environment except remove the candidate Torch PYTHONPATH; verify original Torch module/library identity and distinct HIP hash before any control GPU work. Reuse the same live lease and observer, no known-fault cases. If original venv provenance is absent, refuse rather than guess. Do not rebuild the candidate just for this comparison. Exact reviewed source build provenance is still separate. Preserve all original raw artifacts; no upstream merge claim.

## 14 December — superseding disposition: unpatched control fault

[Operator fault report](receipts/gfx803_topk_display_control_fault_operator_20261214.json): control case 3 correct at 0.407 ms (candidate 0.4301 ms, +5.68%); case 5 VM fault and SIGABRT, remaining four cases not reached. Candidate six-case acceptance remains intact, but no complete matched control acceptance exists. Reported sortCommon/WarpMergeSort stack is host evidence, not proof of the actual device instruction or mechanism; no conclusion that the fallback avoids all sort-path faults. The device lease is blocked. Stop all GPU work on this boot and preserve raw evidence. Do not retry for benchmark completeness. Display-active unpatched control campaigns are suspended; case 5 joins known-fault exclusions 0/1/4 for all new display work and default standalone scheduling. Historical acceptance readers retain the original six-case scope for offline evidence. The prior preparation/control instructions above are superseded. Any future independently recoverable-host execution and recovery admission are distinct, not established by this result. No cold cycle requested merely for evidence delivery. Source provenance of the final reviewed wheel remains open. CPU tests for policy change written, not executed.

Maintainer handoff package: [December CSVs and scope](receipts/gfx803_topk_pr8_20261214/README.md). Transcribed operator results, not raw file hashes. Upstream delivery is separate from exact reviewed-wheel build qualification.

## Maintainer reproduction and final reviewed-build closure

See [reproduction and reviewed-build handoff](GFX803_SCHAKA_TOPK_REPRODUCTION_AND_REVIEWED_BUILD_20261214.md). The exact reviewed source hunk audit passed; CPU build/overlay implementation is prepared, actual build and physical qualification remain outstanding. Both arms ran today; only case 3 has a paired timing, and the expected negative control fault on case 5 stopped the remainder. Preserve original evidence and do not replay the control.
