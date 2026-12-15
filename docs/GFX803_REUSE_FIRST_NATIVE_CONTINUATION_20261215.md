# Reuse-first native Nix continuation — 15 December 2026

> **Latest delivery scope (15 December):** [Schaka reuse-first handoff](GFX803_SCHAKA_REUSE_DELIVERY_20261215.md) and [controlling cut](GFX803_EVIDENCE_FIRST_DELIVERY_CUT_20261215.md) supersede earlier mandatory native-source acquisition/build instructions. The full native factory is deferred; preserve it and its checkpoints. Use the existing published reviewed candidate first. No new admission or kernel hardening.

> **Controlling priority correction (15 December):** [Evidence-first delivery cut](GFX803_EVIDENCE_FIRST_DELIVERY_CUT_20261215.md) supersedes earlier P0 assignments. Comprehensive physical teardown is frozen research, not a compatibility delivery gate. Retain historical receipts and excluded candidates; no new admission.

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

## 15 December — native component DAG continuation (current)

The existing Schaka source plan now has a [single native Nix factory entry](../nix/gfx803/native-factory.nix).
It returns separate patched-source and build candidates; it does not return
a final/accepted closure. The already published reviewed TopK wheel is
unchanged. Actual fixed-output hashes, locked transitive dependencies and
Nix evaluation/build remain unpaid. No Docker build, GPU execution or CI.

- [Native libraries](../nix/gfx803/native-libraries.nix) and
  [recipe adapter](../scripts/gfx803_native_library_recipe.py) use Schaka's
  exact pinned rocBLAS, MIOpen, rocSOLVER and MIGraphX recipe blobs and
  original ordered patch drivers. rocBLAS preserves original rmake,
  Tensile logic and fatbin checks. MIOpen and rocSOLVER preserve their
  original CMake flags and copy their freshly built ELF family into a
  new empty output rather than overwrite an imported stock library.
  Loader checks restrict known ROCm families to explicitly selected
  owners; the audit is scoped to the selected loader environment, not a
  proof of all link-time CMake inputs. rocSOLVER consumes the new rocBLAS.
  MIOpen requires a fixed offline dependency prefix. MIGraphX exposes
  patched source only pending exact rbuild/cget dependency acquisition.
- The existing SGEMM recipe now supports selected native rocBLAS and
  ROCr/CLR outputs without silently changing the imported bootstrap
  mode. The native factory uses that path.
- [Triton](../nix/gfx803/native-triton.nix) splits the original
  [build recipe](https://github.com/Schaka/rocm-gfx803/blob/8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78/scripts/build/triton.sh)
  into patched source, LLVM/MLIR and wheel candidates. LLVM's immutable
  revision/repository must match the actual Triton cmake/llvm-info.json.
  Original four patch drivers, GCC compiler build, RTTI, ABI-breaking
  setting, FileCheck and GCN3 checks remain. This LLVM is **not** the
  inherited ROCm compiler/device-library SDK. Schaka's python-base
  Dockerfile inherits that SDK from BASE_IMAGE; exact ROCm compiler
  source identity and source-native SDK derivation remain independent
  obligations, not inferable from the eight original component pins.
- The [local CPU receipt](receipts/gfx803_native_library_triton_cpu_20261215.json)
  records six passing synthetic fixture test methods, one exact-donor
  test skipped. The tested adapter/test Git blobs match the committed
  sources. Nix is unavailable and direct GitHub clone fails in this
  environment. No source patch application, Nix syntax/evaluation/build,
  actual ELF audit, native SGEMM branch test, or full repository tests
  executed in this tranche.

### Current exact remaining delivery

| Cut | Current status and remaining work |
| --- | --- |
| Native recovery P0 | Original QI reclaim and GFX8 invalidation owners re-audited; physical local writer/translation and host DMA completion, original-owner lifetime, mandatory failure disposition and fresh restoration remain open. No new kernel patch. |
| ROCm compiler/device SDK P0 | Imported bootstrap still required; bind exact compiler/device-library source provenance and implement source-native SDK. Triton LLVM candidate is separate. |
| ROCr/CLR, rocBLAS, MIOpen, rocSOLVER, SGEMM P0 | Source-written native DAG, including selected dependency owners; exact transitive locks, Nix evaluation and native compilation remain open. |
| MIGraphX P0 | Original patched-source candidate source-written; rbuild/cget dependency locking and compiled build output open. |
| Frameworks P0 | Triton source/LLVM/wheel candidate derivations source-written; actual build open. PyTorch (including exact reviewed TopK fix), companion wheels, ORT, vLLM and final assembly still open. |
| Original qualification P1 | Reuse original source-owned suites and retained receipts; do not reopen the nine reported passing TopK IDs. |
| Distribution P1 | Independent clean-client restoration, whole-stack admission and actual incremental rollback open. |
| Testing P1 | Consolidated Nix build and appropriate physical acceptance after source integration; no workstation GPU request yet. |
| Schaka acceptance | External; no upstream contact. |

Native physical work is controlled by [the original QI/GFX8 producer audit](GFX803_PHYSICAL_TRANSACTION_20261210.md#original-qi-producer-audit--15-december-continuation).
A new software timeout does not pay the original QI descriptor/status
backing lifetime obligation. Do not promote a candidate or re-run unchanged
native builds based on this audit.


## 15 December — framework and compiler candidate integration (current)

The source-written factory now includes the remaining wheel producers and
a candidate assembly, not merely a proposed component graph.
[native-factory.nix](../nix/gfx803/native-factory.nix) selects explicit
owners, and its optional inputs cannot override those owners.

- [Native SDK](../nix/gfx803/native-sdk.nix) uses the prospective
  [TheRock 10.1 source lock](../nix/gfx803/native-sdk-sources.json):
  TheRock b324869f, AMD LLVM d6f6cb69, SPIRV 4fd57e73, rocm-cmake
  10155d72 and systems 7da43026. LLVM's device-library source explicitly
  contains gfx803. This is an adapted compiler/device-library/COMGR/hipcc
  subset, not a reconstruction of the full TheRock distribution (Flang
  and OpenMP/offload host runtimes are omitted). The source snapshot is
  not proved to be the historical imported base compiler. The existing
  runtime DAG still uses its imported SDK; no native SDK substitution.
- [MIGraphX](../nix/gfx803/native-migraphx.nix) implements an offline
  CMake build candidate using original configuration flags and selected
  native component owners. Exact rbuild/cget dependency acquisition,
  requirements-to-lock equivalence and build remain unverified.
- [Framework producers](../nix/gfx803/native-frameworks.nix) implement
  PyTorch, torchvision, torchaudio, ORT and vLLM candidate derivations
  using [original recipe relocation](../scripts/gfx803_native_framework_recipe.py).
  PyTorch stages the reviewed 31606972 donor and exact warp64/int8/TopK
  sequence; the already published reviewed wheel is unchanged. Its newly
  built candidate must be qualified independently. ORT requires pinned
  Eigen and remaining FetchContent sources. Build Python dependencies
  and source hash inputs still require closure.
- [Triton](../nix/gfx803/native-triton.nix) retains the distinct LLVM
  build. At original Triton 675c5987, cmake/llvm-info.json pins
  triton-lang/llvm-project 4611156032e1ebac68b2b8f6107b1475a7c60800.
- [Prefix composition](../nix/gfx803/native-prefix.nix) excludes
  imported replacements by alias and resolved filename, including
  MIGraphX Python extensions; it rejects conflicting native owners.
  [Final candidate](../nix/gfx803/native-final.nix) selects exact wheel
  owners, stages original vLLM kernel artifacts, and implements CPU
  import, distribution version, provider and loader owner checks.
  These checks are source-written, not executed on a native closure.
- [Local receipt](receipts/gfx803_native_framework_prefix_cpu_20261215.json):
  11/11 CPU fixture tests passed, including five exact donor script
  relocation/shell-syntax subcases; the four original donor Git blobs
  and local adapter/test blobs were verified. Synthetic wheel checks
  do not constitute actual wheel qualification. Nix is unavailable
  locally; no Nix evaluation, compilation, patch application, native
  import/loader audit or GPU execution occurred.

### Remaining controlling delivery cut

| Priority | Owner | Remaining work |
| --- | --- | --- |
| P0 | Native recovery | Three physical cuts, mandatory failure ownership, restoration. Original detach re-entry and QI destruction owner audit; no new kernel patch. |
| P0 | ROCm SDK | Prospective compiler subset source-written; exact historical compiler provenance, source hashes, native build and coherent SDK integration open. |
| P0 | ROCr/CLR, SGEMM, rocBLAS, MIOpen, rocSOLVER | Transitive locks, Nix evaluation, native compilation and dependency qualification. |
| P0 | MIGraphX | Offline build derivation source-written; original transitive dependency acquisition/lock equivalence and compilation open. |
| P0 | Triton | Exact nested LLVM source pin identified; LLVM and wheel builds open. |
| P0 | PyTorch, companions, ORT, vLLM | Candidate derivations source-written; exact input locks, build, wheel and ABI qualification open. |
| P0 | Final assembly | Candidate composition and CPU audit source-written; actual build, loader identity and complete closure remain open. |
| P1 | Compatibility | Consume original retained tests; resolve actual failures, not duplicate routine TopK campaigns. |
| P1 | Distribution | Independent clean-client restoration, incremental rollback and whole-stack admission. |
| P1 | Consolidated testing | Source lock and Nix build execution followed by applicable physical acceptance. |
| External | Schaka | Consolidated maintainer review; no upstream contact yet. |

See [native physical transaction](GFX803_PHYSICAL_TRANSACTION_20261210.md#native-detach-and-remapper-destruction--15-december-framework-continuation).
No published runtime replacement, release promotion, GPU run or reboot.


## 15 December — exact source acquisition and compiler selection (current)

[Prospective source plan](../nix/gfx803/prospective-source-plan.json)
binds all eight original Schaka component pins; the reviewed torch and
original Triton pair are preserved. Release branch/tag tips were read on
15 December. This is NOT historical imported-image provenance.

The pinned Nixpkgs (5b2c2d84) fetchgit defaults fetchSubmodules to true,
whereas nix-prefetch-git defaults it to false. All relevant factory
fetch modes now explicitly agree with the acquisition helper.
[Resumable source acquisition](../scripts/gfx803_native_source_hashes.py)
validates returned URL, commit, recursive SHA256 and checkout mode,
checkpoints each complete fetch, reuses identical acquisition rows and
projects the completed Git inventory into factory inputs. It covers 16
core Git acquisition keys and 14 CGet keys with the optional CGet plan
(one SDK/system identity is shared). It has not been run against Nix;
no Nix fetch hashes have been fabricated. A complete Git checkpoint is
not a complete dependency archive or Python wheel lock.

[Native SDK](../nix/gfx803/native-sdk.nix) now materializes selected
compiler, device-library, COMGR, HIPCC and ROCm CMake payloads, including
tool aliases, headers and package configs. Explicit useNativeSdk in
[native-factory.nix](../nix/gfx803/native-factory.nix) connects that
prospective compiler subset to ROCr/CLR, math libraries, SGEMM and the
composed framework prefix. This path does not fall back to the imported
compiler; the native subset and ancillary closure remain unbuilt.
The final loader audit now checks COMGR ownership. Historical imported
compiler equivalence and full TheRock host runtime coverage remain open.

The original [MIOpen](../nix/gfx803/miopen-dependency-inputs.json) and
[MIGraphX](../nix/gfx803/migraphx-dependency-inputs.json) retained
requirements each have eight entries after Schaka's exclusions.
[CGet source owners](../nix/gfx803/native-cget-sources.json) pin the
original MIOpen ROCm recipe catalog, observed MIGraphX rbuild/catalog
owners, and the direct Git requirements. The catalog supplies exact
bzip2 1.0.8 and SQLite 3.50.4 archive SHA256 and original CMake recipe
blobs. [Native CGet base](../nix/gfx803/native-cget-base.nix) builds
these two archive candidates, exposed through the factory. Other
CGet transitive resolution, rbuild/cget Python dependencies, MIGraphX
Eigen 5.0.1 archive hash and actual dependency-prefix assembly remain
open. Do not treat the catalog pin as a completed CGet dependency lock.

ORT's [44 original archive declarations](../nix/gfx803/ort-dependency-inputs.json)
are retained, including original SHA1s. [Archive mirror](../nix/gfx803/native-ort-mirror.nix)
and [binding helper](../scripts/gfx803_ort_offline.py) select a prospective
Linux subset (23 archives), validate original deps.txt identity and
selected archive bytes, rewrite URLs to local paths, and deliberately
leave unselected archive paths absent. No external source-directory
override except Schaka's existing exact Eigen checkout. This keeps the
original ORT PATCH_COMMAND steps, unlike FETCHCONTENT_SOURCE_DIR
overrides. Actual active archive coverage and native build remain open.

[CPU receipt](receipts/gfx803_native_source_acquisition_cpu_20261215.json):
9/9 local fixture methods passed, tested blob hashes match the committed
helper/test files. A separate CMake 3.31 synthetic archive fixture
confirmed local SHA1-checked FetchContent still executes PATCH_COMMAND.
No Nix available; direct clone failed DNS. No Nix evaluation, source
hash fetch, compilation, native closure or physical GPU qualification.

### Updated remaining controlling cut

| Priority | Owner | Remaining |
| --- | --- | --- |
| P0 | Native recovery | All three physical cuts, mandatory original-owner failure disposition, fresh restoration. No new kernel implementation in this tranche. |
| P0 | ROCm SDK | Native selection source-written; acquire exact fetch hashes, evaluate/compile subset, close ancillary/full SDK dependencies and historical provenance. |
| P0 | ROCr/CLR, SGEMM, math libraries | Exact source acquisition, complete dependency builds and actual native qualification. |
| P0 | MIOpen/MIGraphX | Direct requirements and catalog identities retained, original bzip2/SQLite build candidates written; remaining transitive locks, full offline prefix build and qualification open. |
| P0 | Triton | Exact source pin; native LLVM and wheel build pending. |
| P0 | Remaining frameworks | ORT archive owner binding implemented; remaining Python/dependency locks, all native wheels and ABI acceptance open. |
| P0 | Final assembly | Selected compiler path source-written; actual build/import/loader closure open. |
| P1 | Original compatibility | Reuse retained suites, classify actual failures. No redundant TopK runs. |
| P1 | Distribution | Independent clean-client restore and rollback. |
| P1 | Consolidated testing | Native build and appropriate physical acceptance. |
| External | Schaka | Maintainer review; no contact. |

No publication, activation, host fallback, GPU command, CI request or
reboot. The published reviewed wheel remains unchanged.


## 15 December — native offline dependency producers and consumer binding (current)

The prospective CGet source inventory from the preceding tranche now has
source-written build owners, rather than merely recorded requirements.
[Native CGet dependencies](../nix/gfx803/native-cget-deps.nix) provides
eight MIOpen and nine MIGraphX outputs (SQLite shared; distinct JSON and
Eigen versions). The additional MIGraphX zlib 1.2.12 owner is from the
original ROCm recipes protobuf requirements.txt, blob
66c4b81d69c51826e3ae9ca1a22e74a0153aec5f. Its original package.txt blob
2d000c29c6c170b9df0c09f3697a14146981cb10 declares the archive SHA256 used
by the new derivation. The protobuf v30 source's abseil-cpp.cmake accepts
a local selected Abseil config and supports protobuf_LOCAL_DEPENDENCIES_ONLY.
The Eigen 5.0.1 archive still requires actual byte acquisition/hash.
The prospective direct route replaces the online rbuild/cget invocation,
not historical rbuild resolver equivalence.

[Consumer binding](../scripts/gfx803_cget_closure.py) checks the original
retained requirements, distinct explicit owner paths and the actual
configured CMake cache selections for the supported package groups. Both
consumers call it inside their derivations. The old externally acquired
dependency-prefix routes remain available, not implicitly promoted to the
new route. Cache binding does not establish every possible dynamic link,
system dependency or CMake invocation in a transitive build. Source hashes,
Nix evaluation and actual compilation remain outstanding.

MIOpen and rocSOLVER adapters previously copied only the shared library,
relying on the Docker base to provide development exports. The original
native build flags are retained; these adapters now install their matching
headers, CMake package exports and libraries to the fresh owner prefixes.
MIOpen database installation is restricted to gfx803, and FetchContent is
disconnected. The output audit requires public headers and CMake package
config files as well as the previously retained ELF/fatbin gates. No claim
that these install paths have been exercised with actual ROCm sources.

[Native ancillary owners](../nix/gfx803/native-ancillary.nix) uses the
original rocm-libraries prospective commit and checked top-level CMake blobs
to source-write rocRAND, rocPRIM, hipRAND and hipBLAS-common derivations.
The native compiler branch binds these into its library/prefix graph, with
rocRAND available to MIOpen and rocPRIM/hipBLAS-common available to the
BLAS/solver consumers. The prefix accepts the two header-only owners by
their public headers rather than requiring fictitious shared libraries.
Final loader auditing recognizes the additional RAND families.
These are uncompiled candidates; the remaining ancillary owners (including
HIP BLAS/FFT/SOLVER/SPARSE wrappers, rocFFT, rocSPARSE, rocm-core/SMI,
other original framework dependencies) and exact full SDK coverage remain
open. No host or imported fallback in the selected native compiler lane
is introduced by this change. Imported bootstrap mode is unchanged in scope.

[Local CPU receipt](receipts/gfx803_offline_dependency_binding_cpu_20261215.json):
3/3 test methods (two consumer scopes, missing/aliased/changed/refused cache
controls), plus two relocated shell bodies and their patch stages checked
with sh -n, six refusal controls. The tested relocation leaf is 3133 bytes,
FNV-1a cdf9175, identical to the committed function region. These are
synthetic shell/cache fixtures, not full actual donor builds. Nix remains
unavailable, direct clone DNS fails; no Nix build or evaluation claimed.

### Remaining controlling cut

| Priority | Owner | Remaining |
| --- | --- | --- |
| P0 | Native recovery | Three physical cuts, original-owner mandatory failure containment and fresh restoration. No new kernel candidate in this tranche. |
| P0 | ROCm SDK | Native compiler build, source hashes, remaining ancillary owners and historical provenance. First four ancillary owners source-written. |
| P0 | ROCr/CLR, SGEMM, rocBLAS / rocSOLVER | Native build and qualification, remaining dependencies. Solver development output now source-written. |
| P0 | MIOpen / MIGraphX | Offline direct dependency producers and consumer cache binding source-written. Acquire hashes including Eigen archive; qualify all dependency outputs, system/transitive inputs, native library and Python ABI. |
| P0 | Triton | Native LLVM and wheel build. |
| P0 | Remaining frameworks | Python locks, remaining native SDK closure, actual wheels and qualification. |
| P0 | Final assembly | Actual runtime closure, imports, loader/ABI qualification. |
| P1 | Original compatibility | Retain original tests, resolve actual failures without repeating paid TopK work. |
| P1 | Distribution | Independent clean-client restore and rollback. |
| P1 | Consolidated testing | Native compilation and applicable physical acceptance. |
| External | Schaka | Maintainer review after completion; no contact. |

No new GPU dispatch, workstation run request, CI, reboot, release
promotion or upstream communication. Reviewed wheel remains unchanged.

## 15 December — native retirement and ancillary framework implementation (current)

[Local agent handoff](GFX803_LOCAL_AGENT_NATIVE_HANDOFF_20261215.md) is the
build boundary. Source implementation remains here; local agent owns Nix
evaluation and native build evidence. The reviewed TopK wheel is unchanged.

Two excluded native retirement source candidates advance checked detach
consumption and original IQE batch storage retention after a failed drain;
see [physical transaction](GFX803_PHYSICAL_TRANSACTION_20261210.md).
[CPU receipt](receipts/gfx803_native_retirement_framework_cpu_20261215.json)
records 10 detach leaf controls, 129536 ring controls and 8 Python closure
tests. No kernel build or hardware acceptance inferred.

The native compiler branch now has thirteen math/ancillary owners
(including the previous four) and six systems owners. New math owners:
hipCUB, rocThrust, rocFFT, hipFFT, rocSPARSE, hipSPARSE, hipBLAS,
hipSOLVER, plus the hipBLASLt host ABI candidate. New systems owners:
rocm-core, AMD SMI, rocminfo, rocm-smi-lib, rocprofiler-register, hipFile.
Per-consumer prefixes select actual runtime and library parents.
rocFFT binds original SQLite 3.51.3 archive SHA3-256; the fixed-output
SHA256 must be acquired locally. hipSOLVER external OpenBLAS and sparse-off,
rocSPARSE roctx-off, rocThrust libhipcxx-off, and AMD SMI's GPU-only build
are prospective configuration decisions, not historical donor equivalence.

Original reviewed Torch LoadHIP requires hipFile and hipBLASLt ABI.
The latter uses the genuine upstream host implementation with device
production disabled and gfx942 metadata target; it is not gfx803 device
support. No ABI link or dispatch safety claim before qualification.
RCCL/distributed, libhipcxx, remaining profiler and optional SDK components,
transitive system dependencies and full original compatibility stay open.

Original PyTorch pins CMake 4.4.2/setuptools 81.0.0; vLLM requires CMake
below 4/setuptools below 81. Per-component Python environments and lock
inputs are supported, with source manifests and exact metadata snapshots.
Runtime checks enforce the original vLLM common dependency closure,
explicitly record only its unselected original ROCm extras, and still
require all other selected roots and transitive requirements. This is not
a resolved wheel archive lock. Final import/loader checks now cover vLLM,
AMD SMI, independent ORT provider/module presence and ancillary libraries.

| Priority | Remaining gate |
| --- | --- |
| P0 native recovery | Three physical cuts, mandatory failure ownership, fresh restoration. Both new patches remain excluded. |
| P0 SDK / native math | Acquire exact hashes, evaluate and build all selected owners, resolve actual failures, prove ABI/dispatch and remaining SDK closure. |
| P0 MIOpen / MIGraphX / Triton | Compile offline dependency and library graphs, native LLVM and wheel, validate outputs. |
| P0 frameworks / final | Per-component resolved locks, actual wheels, runtime closure, imports and loader evidence. |
| P1 compatibility / distribution | Existing suite failure resolution; independent clean-client restore and rollback; no repeat TopK. |
| External | Schaka review after completion. |

No Nix evaluation, actual native library build, new GPU run, CI,
reboot, host fallback, release promotion or upstream communication.

## 15 December — backing ownership and remaining SDK integration (current)

The original QI destructor now has an excluded source candidate which
retains actual backing on unresolved IQE failure. The checked terminal
consumer and same-MMIO replacement admission consume that sticky failure.
The three physical cuts and mandatory domain/parent teardown remain open;
see the [physical transaction](GFX803_PHYSICAL_TRANSACTION_20261210.md).

TheRock-pinned HIPIFY and libhipcxx sources are now in the native SDK
inventory. HIPIFY is built against the selected LLVM/Clang. libhipcxx
retains the donor header layout (include/hipccl) and package config,
with gfx942 configure metadata and no gfx803 device qualification.
RCCL now has a genuine source-native gfx803 candidate with a configured
target and offload-object gate; no substitution of a supported newer
architecture. Device linker and symmetric kernels are disabled for the
prospective scope. Neither RCCL nor libhipcxx is compiled or qualified here.
Exact inventory extension preserves already acquired matching source
hashes; changed prior inputs are refused.

The final assembly now audits actual selected native family mappings
after imports, explicitly binds AMD SMI's original library, and examines
installed x86_64 ELF shared objects rather than just the first few target
libraries. The alias, resolved pathname, expected owner and unresolved
loader outputs are checked. Four local regression methods passed.
[Receipt](receipts/gfx803_native_backing_sdk_cpu_20261215.json).

A [bounded independent restore runner](../scripts/gfx803_topk_reviewed_restore.py)
reuses the exact original published wheel, overlay, embedded build receipt,
HIP member, closure and CPU import checks. It records initial root absence,
keeps attempt logs and resumes on matching local store identity. It changes
no live links or global cache configuration. Independent client provenance
is externally required; no actual restore or rollback was run here.

Remaining: actual native builds and all transitive dependency/ABI/dispatch
qualification; complete SDK/profiler/optional coverage and exact resolved
Python archive locks; actual retained original compatibility failures;
independent clean-client restoration; three physical recovery cuts and
mandatory original-owner containment/restoration. Keep the reviewed nine
candidate case evidence and separate benchmark protocols unchanged.
No Nix, GPU, CI, reboot, host fallback, release promotion or upstream contact.
