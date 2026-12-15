# Schaka PR #8 — reproducible delivery and reviewed-build closure

## What the December run established

Both arms ran on 14 December on the same reported RX580 boot, ROCm 10.1
runtime and SGEMM shim. The candidate completed six cases; the original
control completed case 3, then reproduced the known instability class on
case 5 (VM fault/SIGABRT). The particular case 5 had previously passed, so
its failure is additional evidence of non-repeatability, not a new RCA.
The source routes are already known: gather and post-selection sort on
unpatched multirow case 5; full-input sort then narrow on the candidate.

See [both December CSVs and provenance](receipts/gfx803_topk_pr8_20261214/README.md).
The four unreached control cases have no December timing; their November
measurements are historical only. One matched timing ratio is +5.68%,
inside the requested 5–10% tolerance. No new unpatched replay is requested.
The original local bytes are not in this repository; the CSVs are
transcriptions of operator results. Retain the raw plan/observer/lease/CSV
artifacts separately. Do not claim 9/9 completion or 120/120 semantics on
the basis of the proposed 120-case test matrix alone.

## 1. Reproduce the measured original November candidate with Nix

Use the existing immutable Schaka image import and candidate composition.
Schaka owns the upstream ROCm and PyTorch build implementation; the local
work is binary import, immutable overlay, benchmark containment and evidence.
The [original candidate guide](SCHAKA_101_TOPK_AND_RELEASE_CANDIDATE_20261110.md)
describes the original runtime selector and the [Nix expression](../nix/gfx803/schaka101-composed-candidate.nix).
The image lock in nix/gfx803/upstream.json is now populated; do not use a
floating tag if it has moved. Original image:

    ghcr.io/schaka/rocm-migraphx-ort-torch-builder@sha256:60ac8963d7d43899d242973e1a346233f350816971419f423883a46609b116ca

Original source: 8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78.
Public wheel cache: https://gfx803-rocm.cachix.org.
Cache public key: gfx803-rocm.cachix.org-1:UTaIREqPZa9yjY7hiMBYG556OrGR6WEhWPjqX4Us3us=
Use the documented Cachix configuration only after reviewing that key.

    cachix use gfx803-rocm
    nix-store --realise /nix/store/0l9bysk6xfx9dsndx9diwqf44x0h6zf2-torch-2.14.0-gfx803-topk-sort-fallback-20261110

If the original import is absent, import the immutable digest directly
with the existing rootless importer (large download; no GPU):

    nix develop .#gfx803-oci-build -c bash scripts/import-schaka-oci-to-nix.sh \
      --image ghcr.io/schaka/rocm-migraphx-ort-torch-builder@sha256:60ac8963d7d43899d242973e1a346233f350816971419f423883a46609b116ca \
      --source-revision 8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78 \
      --with-venv --out out/schaka-oci/import-101-pinned

The importer writes candidate.json, component-sources.json, runtime-env.json,
and link/relocation reports. Use the actual store_paths.rocm and
store_paths.venv from that same candidate.json; never mix ROCm versions.
If you already have the original import, reuse it. The old bootstrap also
writes candidate-runtime-selector.json when its floating release tag still
matches the lock. Do not require another import solely for the selector.

    IMPORT=/absolute/path/to/original/import/candidate.json
    ROCM=$(jq -er '.store_paths.rocm' "$IMPORT")
    VENV=$(jq -er '.store_paths.venv' "$IMPORT")
    WHEEL=/nix/store/0l9bysk6xfx9dsndx9diwqf44x0h6zf2-torch-2.14.0-gfx803-topk-sort-fallback-20261110
    NIXPKGS=$(nix flake archive --json . | jq -er '.inputs.nixpkgs.path')

    nix-build nix/gfx803/schaka101-composed-candidate.nix \
      --arg pkgs "(import $NIXPKGS { system = \"x86_64-linux\"; })" \
      --argstr rocmStore "$ROCM" --argstr venvStore "$VENV" \
      --argstr wheelStore "$WHEEL" -o out/topk-original-overlay

The derivation checks the original fixed SHA-256 and preserves the original
interpreter and ROCm loader roots. CPU-only import check (no cuda calls):

    out/topk-original-overlay/bin/gfx803-schaka101-python -c \
      'import torch; print(torch.__version__, torch.version.hip, torch.__file__)'

The wheel is public; availability of every runtime closure store path on a
clean client has not been verified. Reimport from the pinned OCI digest if
needed. Neither the wheel nor the overlay is an unrestricted release.

## 2. Our remaining obligation: exact final reviewed wheel

[Source audit](receipts/gfx803_topk_reviewed_source_audit_20261214.json):
both final-review hunks matched the exact d70fd61 PyTorch source and the
local retained diff is identical. This closes source-level consistency,
not the historical wheel's compiler/build identity.

Use the exact fork revision, not a mutable PR branch:
31606972555846a3d5ba15fc4abcc1d01cb09ef7. The original builder already
has the correct per-file -O0 workaround, patch driver and wheel-only target.
The new [local build owner](../scripts/gfx803_topk_reviewed_build.py) reuses
these without CI or GPU devices. It checks exact source objects, original
component pins, immutable base and MIGraphX image references, effective
bake flags, local-only wheel export, patch application log and wheel/HIP
member hashes. It refuses to call an unrecorded old wheel the reviewed build.

First recover the actual original build inputs from retained image/build
records; if unavailable, select and explicitly record immutable compatible
build inputs and label the result a fresh build, not byte-identical to
November. The MIGraphX image must carry the matching original source and
component pin labels. Do not invent image digests. The base image and
apt/package resolver inputs are distinct from the final imported image;
the wrapper does not guarantee bit-for-bit reproducibility across builds.

    git clone https://github.com/chboishabba/rocm-gfx803.git /absolute/review-source
    git -C /absolute/review-source checkout --detach 31606972555846a3d5ba15fc4abcc1d01cb09ef7

Set BASE to the recorded rocm/dev-ubuntu-26.04@sha256:... digest reference,
MIG to the recorded ghcr.io/schaka/rocm-migraphx-builder@sha256:... digest
reference. Use the same IMPORT manifest as section 1. Docker Buildx, skopeo
and Nix must be available on the CPU build host.

    python3 -m unittest discover -s tests -p 'test_gfx803_topk_reviewed_build.py' -v

    python3 scripts/gfx803_topk_reviewed_build.py \
      --review-root /absolute/review-source --import-manifest "$IMPORT" \
      --base-image "$BASE" --migraphx-image "$MIG" \
      --out /absolute/topk-reviewed-plan

Inspect the resulting bake-plan.json. The plan action does not compile.
For the actual local CPU build, use a fresh output and add --execute:

    python3 scripts/gfx803_topk_reviewed_build.py \
      --review-root /absolute/review-source --import-manifest "$IMPORT" \
      --base-image "$BASE" --migraphx-image "$MIG" \
      --out /absolute/topk-reviewed-build --execute

Only a successful build yields build-receipt.json and a new Nix wheel
store path. A plan is not a receipt. Preserve build.log, image inspect
files, source owners and original wheel bytes. No GPU work is performed.
The original blocked boot is not cleared by this CPU build.

## 3. Compose the reviewed wheel and deliver

    RECEIPT=/absolute/topk-reviewed-build/build-receipt.json
    REVIEWED_WHEEL=$(jq -er '.wheel_store' "$RECEIPT")

    nix-build nix/gfx803/schaka101-composed-candidate.nix \
      --arg pkgs "(import $NIXPKGS { system = \"x86_64-linux\"; })" \
      --argstr rocmStore "$ROCM" --argstr venvStore "$VENV" \
      --argstr wheelStore "$REVIEWED_WHEEL" \
      --argstr reviewedBuildReceipt "$RECEIPT" \
      -o out/topk-reviewed-overlay

This optional reviewed mode requires the new build receipt and checks both
the wheel digest and extracted HIP member. It preserves the November
default mode and does not certify physical safety or historical binary
identity. Verify CPU import, ABI and actual selected runtime before any
GPU operation. Save the resolved overlay, receipt and closure references.

    out/topk-reviewed-overlay/bin/gfx803-schaka101-python -c \
      'import torch; print(torch.__version__, torch.version.hip, torch.__file__)'
    nix-store -q --references "$(readlink -f out/topk-reviewed-overlay)"
    nix path-info -r "$(readlink -f out/topk-reviewed-overlay)"

A new reviewed artifact needs its own bounded physical qualification on an
admitted boot and a separate disposition of known-fault cases on recoverable
hardware; do not retry the unpatched control on the display GPU. The
[benchmark runbook](GFX803_SCHAKA_TOPK_DISPLAY_QUALIFICATION_20261214.md)
has the observer and policy boundary. Its earlier control instructions are
superseded by the December control fault. Final wheel validation is our
deliverable, not a task delegated to Schaka. Existing strict release
admission remains unchanged. Publish only the correctly labelled artifact,
build provenance and independent clean-client closure checks, not a
fabricated accepted release. No new GPU test or actual reviewed build is
claimed by this handoff.

## 4. Maintainer delivery

Send the two December CSVs and this page to the PR conversation. The PR
diff remains the architecture helper, patch driver, and Docker integration.
Do not include local tooling or documentation as upstream source changes.
Report the known negative control, one matched timing, historical context,
and the final-build qualification status separately. No need to ask the
maintainer to reproduce deliberately faulting controls on the desktop.

## December 14 — post-fault process containment, no observed reset

[Passive operator receipt](receipts/gfx803_topk_postfault_passive_operator_20261214.json): same boot 3d4da2d4-d328-475a-afe7-086738b6740f; faulting PID gone, KFD process sysfs empty, desktop reported functional; no subsequent reported journal faults, resets or reset failures since the initial 12:07:40 VM fault. KWin post-fault counter delta not yet acquired (sudo timestamp expired). This is materially different from the November device-wide wedge. It supports a process-scoped containment candidate without observed reset, not authenticated cessation of all writers, fresh translation, backing or DMA retirement. Existing recovery assembly is a supplied-witness model, not live acquisition. Existing LILA recover() refuses physical recovery and software-only requalification excludes this fault. The lease remains blocked; no new workload, no reset, no same-boot admission authorized. Acquire passive KWin counter delta through existing restricted reader; retain the original incident and raw local artifacts. The Schaka benchmark stopped by policy, not because subsequent compute execution was demonstrated impossible. Reviewed-wheel CPU build remains independent.

### December 14 — post-fault graphics progress confirmed

The [passive operator receipt](receipts/gfx803_topk_postfault_passive_operator_20261214.json) now includes both post-fault KWin snapshots: session 1, PID 1965, generation 2384, DRM client 8, same device and restricted reader. Counter increase 76401974 ns over 5207842944 ns (arithmetic checked). Graphics continued on the existing client without an observed reset. The earlier sudo-counter blocker is superseded. This distinguishes graphics continuity from fresh compute admission. The correct next recovery cut is fault-PASID/process-scoped retirement and fresh compute context admission, not assuming that a device-wide reset is necessary. Existing physical witness models remain supplied-premise models; no authenticated native retirement or fresh compute result follows from the KWin counter. No lease changes, new GPU workload, reset or recovery certification. For Schaka, the unpatched benchmark was stopped by policy, not by demonstrated subsequent device incapacity. No claim that the native recovery patches caused the containment without deployment provenance.

## December 14 — empirical same-boot fresh compute PASS (superseding execution status)

[Operator result](receipts/gfx803_topk_postfault_experiment_operator_20261214.json): one-shot exit 0 on unchanged boot 3d4da2d4-d328-475a-afe7-086738b6740f after prior PID 988320 / PASID 102 VM fault. Original successful patched candidate, fresh PID 1102768, case 2 (2048x128 FP16 k=8), two TopK calls, correct values and indices, complete reported journal with no new fault lines, completed empirical-pass result. Together with the preceding positive same-client KWin counter and journal evidence this demonstrates scoped empirical graphics and fresh compute continuity without an observed reset. Original blocked lease and consumed one-shot marker retained. No general recovery admission, no retry, no physical retirement certificate, no long-duration stability or attribution to undeployed native patches. The 0.5494 ms single timed call with zero warmups is not a performance regression comparison against the original 50-iteration benchmark. Raw workstation files have not been independently retrieved; recorded hashes are operator supplied. Schaka's benchmark control was stopped by policy; subsequent compute was possible. The final reviewed-wheel CPU build and separate qualification remain our delivery responsibility. The current one-shot is consumed; do not execute its earlier instructions again.

## Reviewed-wheel and process-scoped operational delivery

See [operator handoff](GFX803_SCHAKA_TOPK_SCOPED_DELIVERY_20261214.md): CPU-only reviewed artifact resolution/build/composition, finite original and reviewed candidate scopes consuming the exact successful probe, then verified candidate packaging and explicit publication. No general lease clearance, physical retirement, full comparison or training admission. New implementation and tests authored; no actual execution or publication claimed.

## Reviewed build/composition completed

See [current reviewed qualification and publication handoff](GFX803_SCHAKA_TOPK_SCOPED_DELIVERY_20261214.md#december-14--exact-reviewed-wheel-built-and-composed-operator-reported). Actual operator-reported build and CPU composition passed. Current ordinary eligible lease qualification replaces the obsolete incident-specific scope for this delivery; no reboot or historical receipt recreation.

## Reviewed candidate published

See [current publication and independent restoration handoff](GFX803_SCHAKA_TOPK_SCOPED_DELIVERY_20261214.md#december-14--reviewed-artifact-gpu-qualification-and-cachix-publication-completed). Exact reviewed wheel qualified 5/5 and Cachix publication reported complete; independent clean-client restoration and upstream acceptance remain. No reboot or unpatched replay.
