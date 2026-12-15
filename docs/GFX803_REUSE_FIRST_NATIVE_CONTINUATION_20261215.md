# Reuse-first native Nix continuation — 15 December 2026

Schaka's source recipes, fixes and original tests remain the donor.
The published reviewed TopK candidate is unchanged. The four existing
workstreams are integration, evidence, independently discovered defects
and native distribution.

## Exact component graph correction

At [Schaka's adopted 8fdcf7b source](https://github.com/Schaka/rocm-gfx803/tree/8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78),
docker-bake.hcl declares python-base and a separate sgemm-shim target
consuming rocblas. The old graph omitted both. The amended graph
preserves these direct build dependencies (wheel-only targets are
projections of parent builds). A shim-only recipe change affects shim
and final, not PyTorch. A base SDK change affects all components. The
historical final image digest does not identify the base compiler/OS image;
the current import-manifest comparison is conservative when that input
is unbound or Schaka's recipe revision changes. Exact recipe-level
change acquisition is implemented in the prospective source planner below.

Upstream main was inspected at 1d42ea654801643e51c52d0b5b53fadb260d7d45
(December 10); reviewed PR #8 remains 31606972555846a3d5ba15fc4abcc1d01cb09ef7.
Do not silently advance the adopted runtime pin.

## First source-native Nix component: Schaka SGEMM shim

nix/gfx803/native-sgemm-shim.nix stages the four original donor files
using their exact Git blob identities, relocates only paths in Schaka's
original script, invokes the selected imported 10.1 hipcc and retains the
original compile flags and three marker checks. No replacement kernels
or copied algorithm. No use of host ROCm or unrelated Nixpkgs ROCm.
It records compiled-library, compiler, recipe and link dependency evidence.

This is a bootstrap build against the already imported SDK, not an
entirely source-built SDK. Missing/mismatched compiler, headers or
libraries cause an explicit build failure. It does not activate the
new shim, replace the published overlay, or qualify GPU correctness.

From the full compatibility checkout, CPU-only, using the actual original
Schaka source checkout (no GPU lease mutation):

    nix develop .#gfx803-oci-build
    SCHAKA=/actual/clean/Schaka-checkout
    OVERLAY=/nix/store/prj453g5jjbhwy2lhs082llf83y82i6p-gfx803-schaka101-torch-candidate-overlay
    ROCM=$(readlink -e "$OVERLAY/rocm")
    PKGS=$(nix flake archive --json . | jq -er .inputs.nixpkgs.path)
    nix-build nix/gfx803/native-sgemm-shim.nix \
      --arg pkgs "(import $PKGS { system = \"x86_64-linux\"; })" \
      --argstr rocmStore "$ROCM" --argstr schakaSource "$SCHAKA" \
      -o result-native-shim
    cat result-native-shim/share/gfx803/receipt.json

The four exact files are checked at build time, so an otherwise
different checkout cannot substitute different recipe or kernel bytes.
Nix evaluation/build has not been executed in the assistant environment.
If the imported SDK lacks hipcc, headers, or coherent compiler
dependencies, acquire the source-matched SDK, not host ROCm.
Preserve the working published closure until native ABI/numerical
qualification is paid.

Next native source owners: compiler/device-libraries SDK and ROCr/CLR,
then rocBLAS/MIOpen, rocSOLVER/MIGraphX, framework wheels, Triton/final
assembly. Reuse the actual ordered patch drivers and CMake/rmake
recipes. No reason to rebuild the entire existing qualified wheel just
to produce evidence of native source compilation.

## Evidence and new-defect integration

The existing coverage report rejected every second CTest suite in the
same layer before checking exact suite identity. The correction permits
distinct ROCRTST and KFDTest inventories in one layer and retains
duplicate-identity rejection and separate runtime roots. Existing
source-owned suite receipts and new application evidence should be
consumed via this atlas, not a new parallel test framework. Vulkan
success is not HIP API qualification. No GPU reruns are required
for this source correction.

Native physical lifetime, writer/translation cessation and restoration
remain the controlling G2/G3/G4 defect lane; the published candidate
does not prove general fault containment. Keep the original source and
receipt boundaries. No routine reboot, host runtime fallback, independent
clean-client restoration by this operator, or CI.


## Prospective source-level incremental plan

The graph now supports clean source checkouts and exact prospective base image
references. Use the original imported candidate.json for all eight component
pins, and the already resolved base_image from the reviewed inputs receipt.
This is a prospective recipe plan, not historical base-image attestation.

    python3 scripts/gfx803_component_graph.py \
      --candidate "$IMPORT/candidate.json" \
      --recipe-root "$SCHAKA" \
      --recipe-revision "$(git -C "$SCHAKA" rev-parse HEAD)" \
      --base-image "$(jq -er .base_image "$REVIEW_INPUTS/inputs.json")" \
      --out "$PLAN_OUT"

Add --compare "$PREVIOUS_PLAN" to compare exact source endpoints in the
same checkout. Both commit objects must be present. Known independent
recipe changes invalidate only their owners and dependent components;
unknown shared paths, Bake changes, unbound base or changed base
invalidate conservatively. A documentation/license-only change is retained
at final assembly. This is a logical native-build planning graph, not a
promise about the Docker BuildKit cache's directory-mount invalidation
behavior. No component pin or currently published runtime is changed.


## Accumulate actual application evidence without replay

The existing coverage report now accepts typed operator summaries as
additional observations, never as new original CTest/OpInfo passes. It
recognizes the exact reviewed TopK publication and four-case follow-up, the source-complete packed
Vulkan campaign and the earlier same-boot empirical TopK experiment.
These are deliberately different backends, boot and source/binary scopes.
The report retains original counts, withheld cases, source-limited duration,
invalid autoregressive readout, and absence of physical retirement evidence.

    python3 scripts/gfx803_rocm_coverage_report.py \
      --operator-receipt docs/receipts/gfx803_topk_reviewed_publication_operator_20261214.json \
      --operator-receipt docs/receipts/gfx803_topk_reviewed_followup_20261215/operator.json \
      --operator-receipt docs/receipts/gfx803_nix_radv_full_source_campaign_operator_20261214.json \
      --operator-receipt docs/receipts/gfx803_topk_postfault_experiment_operator_20261214.json \
      --out "$COVERAGE_OUT"

Add existing original CTest and Schaka suite receipts using the already
documented options, not additional executions solely for this aggregation.
Operator summaries remain weaker than raw independently validated receipts.
The separate reported observations do not close the original OpInfo failures,
native recovery gates, full Schaka benchmark or production 900-token/s
contract. Future workload receipts should extend this existing fan-in
using typed source-owned acceptance schemas, not infer API support from
application names.

## CPU testing phase

[Local CPU test receipt](receipts/gfx803_reuse_first_cpu_20261215.json): 12/12 component graph tests, 6/6 shim recipe tests and 13/13 independent operator-observation fixture checks passed. Mirrored Python source/test files match their committed Git blob identities. Schaka's actual original recipe matches its pinned Git blob, and the path-relocated original passes POSIX shell syntax checking. These are not the full coverage-report integration suite or Nix evaluation/build. The Nix wrapper now limits imported library search paths to the original build and loader audit; Nix Python evidence tools run outside that scope. This Nix-only adjustment remains unevaluated. No hardware execution or published artifact modification.

## 15 December — controlling reduced recovery cut

See [updated native retirement max-cut](GFX803_PHYSICAL_TRANSACTION_20261210.md#15-december--reduced-physical-max-cut-and-exact-checked-snapshot).
Already reported native Linux/ROCr builds and linkage and historical SMP
regression are credited; current deployed identity and physical acceptance
are separate. Physical producers, original-owner lifetime domination and
the native retirement/restoration transaction remain the controlling cuts.
The isolated exact checked-fence clone correction preserves retained
dependencies and rolls back private clone allocation failures; CPU leaf
controls passed. No build profile change, new physical authority, GPU
run or reboot.

## 15 December — re-audited controlling Schaka/Nix delivery cut

The [follow-up receipt](receipts/gfx803_topk_reviewed_followup_20261215/operator.json)
and [combined CSV](receipts/gfx803_topk_reviewed_followup_20261215/combined-reviewed.csv)
supersede the earlier four withheld IDs. All nine reviewed candidate case IDs
are now reported passed across two campaigns. The 5/10 warmup and ordered-FP32
versus same-dtype multiset protocols remain separate. No successful historical
unpatched baseline exists for 0,1,4. The raw acceptance/plan bytes are not
retrieved. Maintainer acceptance and independent clean-client restoration
remain open; neither requires another routine GPU benchmark. No upstream
contact, no repeat publication, no physical retirement or release promotion.

The existing observation aggregator now joins the two receipts only on exact
review head, overlay and wheel store, wheel/HIP/build hashes, runtime version
and architecture, disjoint original withheld partition, and case signatures.
A follow-up alone or a different artifact does not receive combined coverage.
OpInfo/CTest denominators and hardware/release flags remain unchanged.
Local isolated Python fixture: 9 receipt controls passed (two orders, four
promotion refusals, failed-index refusal, standalone and mismatched binary).
Repository integration tests are committed but not executed in this environment.

### Native factory — ROCr/CLR actual source continuation

[Native ROCr/CLR Nix](../nix/gfx803/native-rocr-clr.nix) introduces separate
patchedSource and candidate outputs. The [recipe adapter](../scripts/gfx803_native_rocr_recipe.py)
preserves Schaka's original recipe at 8fdcf7b and twelve ordered patch drivers;
the original recipe and build-jobs Git blobs are checked. Fixed-output fetches
require real Nix source hashes for the exact Schaka and ROCm systems revisions;
the latter comes from the existing prospective source plan. The original
patch stage and build stage are split, with the original CMake options and
ROCr-before-CLR order retained. The build uses a separate new installation
prefix and imported compiler SDK, not a claim of a complete native SDK.
The adapter refuses unresolved libraries, native runtime dependencies escaping
the new output, and compiler-library mixing; it retains source and artifact
evidence. It does not activate the result or substitute for recovery patches.

Local exact donor recipe blob 2b8f5952a6c63993ab7e89afaa36e2f18dcbd7be
was verified; relocated leaf passed two POSIX shell syntax checks and four
shape/order refusals. This is not a Nix evaluation or patch application.
Nix is absent in the assistant environment, and direct GitHub checkout is
unavailable. Fixed-output fetch hashes, native CMake configure/link and
the imported SDK dependency identity must still be verified; the new
split-prefix recipe may expose missing SDK or Nix build dependencies.
No operator build requested until the remaining source owners are integrated.

| Remaining delivery | Status / exact exit |
| --- | --- |
| Reviewed TopK | 9/9 IDs operator-reported; raw receipts and maintainer acceptance external; no matched A/B claim |
| Factory A/B | working imported candidate, published scoped wheel; independent clean-client restoration and whole-stack admission open |
| Factory C | SGEMM shim, ROCr/CLR recipe/derivations source-written; Nix evaluation/build open; compiler/device SDK, rocBLAS/MIOpen, rocSOLVER/MIGraphX, framework wheels, Triton and final assembly remain |
| Factory D | exact prospective rebuild planner implemented; actual incremental native builds, promotion and rollback open |
| Native recovery | prior joined Linux/ROCr linkage and historical SMP credited; actual GPU-local writer/translation completion, durable original ownership, mandatory failure disposition, fresh restoration and physical acceptance open |
| Original qualification | reuse retained CTest/OpInfo and source-owned tests; unqualified APIs and actual failures remain separate from TopK |

The native recovery source cut is still controlled by
[GFX803_PHYSICAL_TRANSACTION](GFX803_PHYSICAL_TRANSACTION_20261210.md#15-december--reduced-physical-max-cut-and-exact-checked-snapshot).
Do not rebuild unchanged profiles, equate an isolated CPU fixture with physical
completion, or require LILA throughput for the Schaka contribution.
