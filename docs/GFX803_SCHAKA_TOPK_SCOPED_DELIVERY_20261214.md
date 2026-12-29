# December 14 — reviewed wheel and process-scoped operational delivery

The [successful one-shot](receipts/gfx803_topk_postfault_experiment_operator_20261214.json)
pays empirical fresh compute continuity, not native physical retirement.
Both lanes below reuse existing owners. No ordinary lease clearance, physical
retirement assertion, unpatched replay, reset or training admission.

## A. Reviewed wheel — CPU-only build and composition

Use a clean worktree of this repository, the retained original import
manifest (the **candidate.json** containing store_paths, not the selector),
and a clean detached checkout of the exact reviewed fork:

    git -C /absolute/review-source checkout --detach 31606972555846a3d5ba15fc4abcc1d01cb09ef7
    IMPORT=/absolute/path/to/original/import/candidate.json
    REVIEW=/absolute/review-source
    OUT=/absolute/new/topk-reviewed-delivery

The base and MIGraphX digest resolver inspects the existing upstream tags
without pulling the layers. It requires the original MIGraphX source and
all eight component pins to match the import manifest. The base tag is a
fresh immutable resolution, not proof of the historical base digest.
If the tags moved, pass the actual recorded digest references with
--base-ref and --mig-ref; do not weaken the pin check.

    python3 scripts/gfx803_topk_reviewed_delivery.py resolve \
      --import-manifest "$IMPORT" --output "$OUT/inputs"
    BASE=$(jq -er .base_image "$OUT/inputs/inputs.json")
    MIG=$(jq -er .migraphx_image "$OUT/inputs/inputs.json")
    python3 scripts/gfx803_topk_reviewed_build.py \
      --review-root "$REVIEW" --import-manifest "$IMPORT" \
      --base-image "$BASE" --migraphx-image "$MIG" --out "$OUT/plan"
    python3 scripts/gfx803_topk_reviewed_build.py \
      --review-root "$REVIEW" --import-manifest "$IMPORT" \
      --base-image "$BASE" --migraphx-image "$MIG" --out "$OUT/build" --execute

Actual build runs Schaka's original wheel-only Buildx target with no GPU
devices, exact reviewed source, pinned PyTorch and -O0. Local wheel export,
no cache publication. The build can be lengthy; use your normal CPU build
terminal and keep the log. The plan and build paths must be fresh. No CI.

    python3 scripts/gfx803_topk_reviewed_delivery.py compose \
      --build "$OUT/build" --output "$OUT/composed"

Compose checks build plan, original source objects, image inspection, log,
wheel and HIP member hashes, both original Nix runtime roots, embedded
receipt, CPU Torch import and closure references. No GPU submission is
requested by resolve/build/compose. A build failure or missing immutable
inputs must be reported, not silently replaced by another artifact.

## B. Process-scoped operational readmission — current boot only

Two bounded candidate-only scopes, original then reviewed. The original
scope is independent of CPU build completion. Both require the exact
successful prior probe bytes, original accepted candidate artifacts,
unchanged blocked lease, unchanged boot and no subsequent fault/reset
lines, empty KFD process inventory, same advancing KWin context, complete
independent host observer, pinned runtime and explicit local operator
residual-risk acknowledgement. The supervisor guard and ordinary lease
lock are shared with existing owners. Each scope has one durable per-boot
ticket; each case has one durable child-start marker. Failure stops the
scope and no retry is allowed. Normal lease remains blocked even after
both passes. No physical retirement certificate is manufactured.

Each scope runs only cases 2,3,6,7,8 in fresh processes (10 warmups,
50 timed calls, plus correctness and sorted-output checks; 90 seconds per
child). Cases 0,1,4,5 remain withheld. This is not the full nine-case
Schaka comparison or general GPU/training admission. A timeout does not
guarantee hardware cessation. Save work and ensure recovery access;
decline execution if the possibility of a system hang is unacceptable.
The old one-shot is consumed and must not be rerun.

Use the same original successful PY wrapper and environment; authenticate
the existing restricted KWin reader in the local tmux terminal:

    sudo -v
    "$PY" scripts/gfx803_topk_scoped_readmission.py prepare \
      --scope original --candidate /tmp/topk-candidate-run-88093814 \
      --probe /tmp/topk-postfault-one-shot-20261214 \
      --plan /tmp/topk-scope-original-plan.json

Preparation is CPU-only and creates no scope ticket. Inspect the plan.
Only if the explicit risk is accepted:

    PLAN=/tmp/topk-scope-original-plan.json
    "$PY" scripts/gfx803_topk_scoped_readmission.py execute \
      --plan "$PLAN" --plan-sha256 "$(sha256sum "$PLAN" | cut -d ' ' -f1)" \
      --output /tmp/topk-scope-original-run

Do not delete a consumed scope ticket or clear state.json. If the
original scope succeeds, the reviewed scope can be prepared when its
CPU build and overlay are complete, provided this boot still matches.
Use the reviewed wrapper while retaining the same non-PYTHONPATH runtime
environment as the original candidate:

    REVIEWED_PY="$OUT/composed/overlay/bin/gfx803-schaka101-python"
    "$REVIEWED_PY" scripts/gfx803_topk_scoped_readmission.py prepare \
      --scope reviewed --candidate /tmp/topk-candidate-run-88093814 \
      --probe /tmp/topk-postfault-one-shot-20261214 \
      --build "$OUT/build" --overlay "$OUT/composed/overlay" \
      --original-scope /tmp/topk-scope-original-run \
      --plan /tmp/topk-scope-reviewed-plan.json

    PLAN=/tmp/topk-scope-reviewed-plan.json
    "$REVIEWED_PY" scripts/gfx803_topk_scoped_readmission.py execute \
      --plan "$PLAN" --plan-sha256 "$(sha256sum "$PLAN" | cut -d ' ' -f1)" \
      --output /tmp/topk-scope-reviewed-run

If the boot changes, the above same-boot scope refuses. Use the existing
independent new-boot admission and normal display candidate runner instead,
with the reviewed wrapper and wheel, original HSA path, pinned LILA
fcaea196 checkout, and five eligible cases. No repeat unpatched controls.
The normal runner's historical result schema is supported by the delivery
adapter; its value-multiset check is narrower than the scoped runner's
additional sorted-order check.

## C. Candidate publication, not whole-stack release

After the reviewed scope has passed, package the actual evidence and
publish to the intended public candidate cache with the operator's normal
Cachix authentication:

    python3 scripts/gfx803_topk_reviewed_delivery.py package \
      --build "$OUT/build" --overlay-receipt "$OUT/composed/overlay.json" \
      --qualification /tmp/topk-scope-reviewed-run \
      --output "$OUT/package"

To publish, use a fresh output directory and add --push --cache gfx803-rocm.
The command verifies the exact qualified wheel, extracted HIP binary and
runtime, all five case results and bound observer receipts before the
explicit Cachix push. It records the push result separately. It does not
mark a full Schaka benchmark or stable whole-stack release accepted.
Independent clean-client restoration remains a separate observed check.
Preserve all raw build, scope, journal and observer evidence; send the
candidate store path, wheel SHA and receipt links upstream after publishing.

## Testing and evidence status

    python3 -m unittest discover -s tests -p 'test_gfx803_topk*py' -v

New CPU tests are source-written; this handoff has not run the build,
Nix evaluation, GPU campaigns or Cachix push. Current one-shot evidence
remains immutable. Native physical retirement and unrestricted recovery
remain open. Scope policy is an explicit residual-risk operational
experiment, not permission for unrelated workloads.

## Current controlling execution handoff

[14 December Nix RADV credit256 and parallel Schaka delivery](GFX803_NIX_RADV_CREDIT256_HANDOFF_20261214.md) records the operator-reported physical PASS and the exact existing generation / 5 / 10 / 30 minute continuation, plus the locked Nix build shell. No routine restart, no mixed host RADV replay. Earlier blocked-readmission and first-run status is historical; preserve its evidence. Physical retirement and final reviewed-wheel acceptance remain independent.

## December 14 — exact reviewed wheel built and composed (operator reported)

[Build/composition receipt](receipts/gfx803_topk_reviewed_build_compose_operator_20261214.json): reviewed source 31606972555846a3d5ba15fc4abcc1d01cb09ef7, wheel d48d38fd700f813b2f3ec74a4ad31b8b985f4fb43f1760dfe7d664ede2560a41, extracted HIP member f91ca4e1687c39e410ba9f61dd19d90e48493d84387fc6471c48ad5b200330c0, successful Nix composition and CPU import (torch 2.14.0+gitd70fd61, HIP 7.16.26385, CUDA not initialized). Build receipt digest 43195a29daa274a0fb8b4f932790101c27c9c0c84cba380e8a915b3f19ecd2eb. The original shallow clone caused a flake archive failure; full clone resolved it. No claim of raw receipt acquisition by this documentation update.

**Next: use the ordinary observed candidate runner, not the historical incident-bound scope.** The prior TopK one-shot/candidate temporary directories are absent on the current boot and are not required by this path. Use the exact fcaea196 LILA TopK owner checkout and restricted KWin helper already installed; if unavailable restore that source checkout without recreating historical execution evidence. Current lease must be independently eligible under the ordinary gate. If it refuses, report current incident and reconcile it through the existing appropriate same-boot owner. No manual lease clear, no reboot, no unpatched control replay.

From the full compatibility clone containing the delivery scripts, in the local authenticated tmux session, with the actual retained build receipt:
    
    OUT=/var/tmp/topk-reviewed-delivery-b10e59ae
    OVERLAY=/nix/store/prj453g5jjbhwy2lhs082llf83y82i6p-gfx803-schaka101-torch-candidate-overlay
    PY="$OVERLAY/bin/gfx803-schaka101-python"
    WHEEL=$(jq -er .wheel_store "$OUT/build/build-receipt.json")
    ROCM=$(jq -er .rocm_store "$OUT/build/build-receipt.json")
    HSA=$(readlink -e "$ROCM/lib/libhsa-runtime64.so.1")
    PLAN="$OUT/reviewed-current-boot-plan.json"
    QUAL="$OUT/reviewed-current-boot-run"

LILA_ROOT must be the actual clean detached fcaea1964e67754b61b6cc3953021cac4db744f8 checkout. Use original HIP environment (not Nix RADV wrapper), resolve actual HSA from the original imported ROCm root; if the symlink differs inspect its real path before continuing. Reuse operator's original gfx803 flags and no competing device workloads. With fresh paths and valid lease:

    sudo -v
    "$PY" scripts/gfx803_topk_display_qualification.py prepare \
      --lila-root "$LILA_ROOT" --hsa-lib "$HSA" --arm candidate \
      --wheel "$WHEEL" --cases 3 6 7 8 2 --plan "$PLAN"

    "$PY" scripts/gfx803_topk_display_qualification.py execute \
      --plan "$PLAN" --plan-sha256 "$(sha256sum "$PLAN" | cut -d ' ' -f1)" \
      --output "$QUAL"

Prepare is CPU only; existing supervisor verifies current boot/lease, mapped HIP/HSA and KWin progress. Five cases only, 10 warmups/50 timed, stop on any refusal. Ordinary receipt's wheel-source label is conservative; the delivery adapter joins actual reviewed build receipt and exact installed HIP member to establish reviewed-artifact binding. No claim of all nine cases or separate sorted-output test for ordinary runner.

After accepted.json exists, run the existing delivery verifier/package with explicit publication:

    python3 scripts/gfx803_topk_reviewed_delivery.py package \
      --build "$OUT/build" --overlay-receipt "$OUT/composed/overlay.json" \
      --qualification "$QUAL" --output "$OUT/published-reviewed" \
      --push --cache gfx803-rocm

Use authenticated Cachix CLI in existing locked bootstrap shell; do not log credentials. Retain build, observed CSV, per-case/observer artifacts and cache-publication.json. Independent clean-client restoration is still separate; no full-stack release promotion. Supply actual final timings and publication receipt to Schaka; previous December evidence may already be sent independently. No repeat old experiment.

## December 14 — reviewed artifact GPU qualification and Cachix publication completed

[Operator publication receipt](receipts/gfx803_topk_reviewed_publication_operator_20261214.json) and [timing comparison](receipts/gfx803_topk_reviewed_20261214/comparison.csv) supersede pending build, GPU qualification and publication status. Actual reviewed head 31606972555846a3d5ba15fc4abcc1d01cb09ef7; five eligible cases 2,3,6,7,8 passed values and indices, and Cachix push reported All done. Five paths pushed, 53 already present. The remaining four cases were withheld, not passed. Raw workstation package receipts remain local; this ledger records operator-reported values, not a fabricated raw CSV.

Published candidate overlay: `/nix/store/prj453g5jjbhwy2lhs082llf83y82i6p-gfx803-schaka101-torch-candidate-overlay`

Published wheel: `/nix/store/7grg5pwifpm8a9vh3ssr61r4z8pcn0i3-torch-2.14.0+gitd70fd61-cp312-cp312-linux_x86_64.whl`

Wheel SHA-256: `d48d38fd700f813b2f3ec74a4ad31b8b985f4fb43f1760dfe7d664ede2560a41`

HIP member SHA-256: `f91ca4e1687c39e410ba9f61dd19d90e48493d84387fc6471c48ad5b200330c0`

Against historical November unpatched medians, the reviewed candidate has 1.10–14.65% lower latency across five measured cases. Case 3 is 3.78% slower than December's earlier unpatched control (different boot), within the discussed 5–10% tolerance on that individual comparison. These are cross-run comparisons, not a full matched nine-case performance experiment. The earlier candidate and the reviewed artifact are separate binaries.

### Independent restoration (CPU-only)

On a genuinely clean Nix client with no candidate already in its store, configure the existing public cache and trusted key:

    cachix use gfx803-rocm
    OVERLAY=/nix/store/prj453g5jjbhwy2lhs082llf83y82i6p-gfx803-schaka101-torch-candidate-overlay
    WHEEL=/nix/store/7grg5pwifpm8a9vh3ssr61r4z8pcn0i3-torch-2.14.0+gitd70fd61-cp312-cp312-linux_x86_64.whl
    nix copy --from https://gfx803-rocm.cachix.org "$OVERLAY" "$WHEEL"
    sha256sum "$WHEEL" "$OVERLAY/torch-site/torch/lib/libtorch_hip.so"
    "$OVERLAY/bin/gfx803-schaka101-python" -c 'import torch; print(torch.__version__,torch.version.hip,torch.cuda.is_initialized())'

Expected two hashes as above, Torch 2.14.0+gitd70fd61, HIP 7.16.26385, CUDA initialized False. Record client/store provenance and actual outputs. A cache push or local already-present path is not an independent restoration test. No GPU commands, unpatched replay, or reboot required. Keep existing local closure.

Maintainer acceptance remains upstream. The scope is candidate-only: clean_client_restore_verified=false, complete_schaka_benchmark=false, release_admitted=false. Preserve these flags until independently paid. No claim of native physical retirement or unrestricted GPU admission.


## December 15 — maintainer's four-case reviewed follow-up

[Schaka's explicit acceptance request](https://github.com/Schaka/rocm-gfx803/pull/8#issuecomment-7704046836)
asks for cases 0, 1, 4 and 5 on the exact final 10.1 wheel. Do not rebuild,
re-publish, repeat the five accepted cases, or run the unpatched fault
controls again. The generic shape denylist remains for all older or
unverified binaries. The normal display runner now admits a separately
selected follow-up for the exact published wheel, installed HIP member,
original immutable overlay, embedded build receipt, interpreter, HSA
and wrapper environment. No arbitrary known-fault override. The lease,
observer and KWin checks and stop-on-failure policy are unchanged.
This is a normal eligible-lease candidate experiment, not physical
recovery or a way to clear a blocked lease. Native recovery candidates
are not established as deployed. A GPU/system hang remains possible.

Reuse the already retained OUT, OVERLAY, PY, WHEEL, HSA and LILA_ROOT
from the December 14 normal-run instructions above. Use the original
HIP environment, not RADV. From the clean updated compatibility checkout:

    sudo -v
    PLAN="$OUT/reviewed-followup-plan.json"
    QUAL="$OUT/reviewed-followup-run"
    "$PY" scripts/gfx803_topk_display_qualification.py prepare \
      --reviewed-followup --lila-root "$LILA_ROOT" --hsa-lib "$HSA" \
      --arm candidate --wheel "$WHEEL" --cases 0 1 5 4 --plan "$PLAN"

    "$PY" scripts/gfx803_topk_display_qualification.py execute \
      --plan "$PLAN" --plan-sha256 "$(sha256sum "$PLAN" | cut -d ' ' -f1)" \
      --output "$QUAL"

The explicit follow-up selection acknowledges residual risk on the sole
display GPU. Each case retains its separate child/observer evidence.
The four cases use the maintainer's ordered FP32-widened CPU comparison,
tie-safe index checks, five warmups and 50 measured iterations. A wrong
result refuses before timing. No continuation after a fault or other
refusal; preserve output and report current lease. No manual lease
clearing or reboot. On success supply actual observed.csv and accepted.json
alongside earlier five-case evidence; these are separate campaigns with
different warmup counts, not a complete matched nine-case A/B. Do not
repackage the old five-case delivery through this four-case result.
Source tests added; GPU execution and actual operator results remain unpaid.

### Four-case handoff — current operational lease

The original maintainer request is still open; the reported successful
December 15 Vulkan discovery is evidence of operational same-boot
continuity only. It does not fill any HIP benchmark row. The adapter
accepts the original pinned LILA owner or the exact ff2974de22f528de93c50f065c40cdebfb276da9
owner used for that continuation, only for the reviewed follow-up.
Use a clean detached checkout of either; do not pass an arbitrary branch.
The observer source is unchanged. The final observer admission precedes
the first timed KWin sample, so host admission latency cannot itself
consume the sampling gap. No lease override.

For the existing published closure the following is the complete local
handoff, using the same local operator and restricted KWin reader:

    OVERLAY=/nix/store/prj453g5jjbhwy2lhs082llf83y82i6p-gfx803-schaka101-torch-candidate-overlay
    PY="$OVERLAY/bin/gfx803-schaka101-python"
    WHEEL=$(readlink -e "$OVERLAY/pinned-wheel")
    HSA=$(readlink -e "$OVERLAY/rocm/lib/libhsa-runtime64.so.1")
    LILA_ROOT=/tmp/lila-topk-ff2974d
    git -C /tmp/lila-ba3c151a worktree add --detach "$LILA_ROOT" ff2974de22f528de93c50f065c40cdebfb276da9
    OUT=$(mktemp -d /var/tmp/schaka-topk-followup.XXXXXXXX)
    sudo -v
    PLAN="$OUT/plan.json"
    QUAL="$OUT/run"
    "$PY" scripts/gfx803_topk_display_qualification.py prepare \
      --reviewed-followup --lila-root "$LILA_ROOT" --hsa-lib "$HSA" \
      --arm candidate --wheel "$WHEEL" --cases 0 1 5 4 --plan "$PLAN"
    "$PY" scripts/gfx803_topk_display_qualification.py execute \
      --plan "$PLAN" --plan-sha256 "$(sha256sum "$PLAN" | cut -d ' ' -f1)" \
      --output "$QUAL"
    python3 scripts/gfx803_topk_display_compare.py \
      --reviewed-followup "$QUAL" --out "$OUT/patched-followup.csv"

Use the existing worktree if it already exists and matches the exact
head. Keep the original HIP environment settings; do not inherit the
RADV runtime shell or run concurrent GPU campaigns. The normal observer,
same-boot lease and stop-on-failure checks remain mandatory.
The export reopens accepted.json, exact plan, observed CSV, observer
finish and all four case evidence digests, validates the reviewed
binary scope, and emits Schaka's original CSV columns in case order.
It does not overwrite previous CSVs, fill missing cases or promote
the separate campaigns to a matched nine-case A/B. Retain the raw
observed.csv and accepted.json too. If the run fails, retain any partial
observed.csv and diagnostics; do not manufacture an accepted export.
No new build, cache push, unpatched fault replay or physical recovery
claim. Source changes and CPU tests are separate from actual GPU evidence.

[Case partition and evidence flow](diagrams/gfx803-topk-followup.puml).

CPU verification of the four-case export: 14 synthetic artifact-bundle
scenarios passed locally, including complete valid export, missing case,
wrong value, invalid timing, wrong wheel, wrong owner, warmup mismatch,
duplicate case, display refusal, observer refusal, scope mismatch, tampered
diagnostic, tampered CSV and absent acceptance. The valid export also
refused overwrite. The tested comparison module matched Git blob
bb374f77bd5e4c609dbb9b4923756f4b8df01bd7 exactly; the executed pure plan
validation regions matched their committed source fingerprints. Benchmark
case metadata was mirrored, not Torch execution. The equivalent
[regression fixture](../tests/test_gfx803_topk_display_compare.py) is
retained in the test suite. No actual GPU rows were produced here.
The case-partition Lean proof is written, not kernel-checked.
The activity diagram was rendered and visually inspected via Graphviz.

### December 15 — all four maintainer-requested cases passed

Operator reports prepare, execution and CSV export exit 0, plus 31/31 CPU
tests. The [follow-up receipt](receipts/gfx803_topk_reviewed_followup_20261215/operator.json)
records cases 0, 1, 4 and 5 on the published reviewed binary. The
[maintainer-format CSV](receipts/gfx803_topk_reviewed_followup_20261215/patched-followup.csv)
and [observed CSV](receipts/gfx803_topk_reviewed_followup_20261215/observed.csv)
were reconstructed from the reported measurements and their exact byte
SHA-256 hashes matched the operator's originals. Raw plan and acceptance
JSON remain on the workstation; only their reported hashes are retained.
The [combined nine-case summary](receipts/gfx803_topk_reviewed_followup_20261215/combined-reviewed.csv)
preserves the two separate campaigns and their different reference and
warmup settings. It is not a complete matched nine-case A/B.

The original minimal reproducer now passes on the exact final candidate.
Case 1 is the synthetic short-row MoE-router shape requested by Schaka;
cases 4/5 are synthetic large-vocabulary sampler shapes, not full model
benchmarks. Case 5 median 3.2123 ms versus historical November unpatched
3.7567 ms (14.49% lower latency, cross-run only). No successful comparable
unpatched timings for 0, 1, 4 are present. Upstream review/merge remains
external. No repeat benchmark, rebuild, publication or reboot requested.
General native physical retirement, clean-client restoration and
whole-stack release remain separate.
