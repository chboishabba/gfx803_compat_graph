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
