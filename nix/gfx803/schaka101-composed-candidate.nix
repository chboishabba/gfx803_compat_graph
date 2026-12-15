# Build a candidate-only immutable overlay with pinned Schaka ROCm and Torch.
# Validate runtime/wheel with gfx803_101_release_assembly.py before building.
{ pkgs ? import <nixpkgs> {}
, rocmStore
, venvStore
, wheelStore
, reviewedBuildReceipt ? null
}:
let
  assertStore = s:
    if builtins.match "/nix/store/[0-9a-z]{32}-[A-Za-z0-9+._?=-]+" s == null
    then throw "expected canonical immutable Nix store path"
    else builtins.storePath s;
  rocm = assertStore rocmStore;
  venv = assertStore venvStore;
  wheel = assertStore wheelStore;
  expectedWheel =
    "/nix/store/0l9bysk6xfx9dsndx9diwqf44x0h6zf2-torch-2.14.0-gfx803-topk-sort-fallback-20261110";
  reviewReceiptFile = if reviewedBuildReceipt == null then null else
    builtins.path { path = reviewedBuildReceipt; name = "gfx803-reviewed-build-receipt.json"; };
  review = if reviewReceiptFile == null then null
           else builtins.fromJSON (builtins.readFile reviewReceiptFile);
  selectedHash = if review == null then
    "0968548982ba69858d2dfe4ec0090ef1ce41ed610f0f9b3b9f38aebe0f0319eb"
    else review.wheel_sha256;
  reviewOK = review != null
    && review.schema == "gfx803.topk-reviewed-build.v1"
    && review.review_head == "31606972555846a3d5ba15fc4abcc1d01cb09ef7"
    && review.pytorch_source == "d70fd61bab718a3d49b053efa8058efc0566b2b0"
    && review.topk_opt == "-O0"
    && review.build_returncode == 0
    && review.gpu_executed == false
    && review.release_admitted == false
    && review.wheel_store == wheelStore
    && review.rocm_store == rocmStore
    && review.venv_store == venvStore
    && review.wheel.sha256 == selectedHash
    && builtins.match "[0-9a-f]{64}" selectedHash != null
    && builtins.match "[0-9a-f]{64}" review.hip_member_sha256 != null
    && review.source_owners."patches/pytorch/gfx803-topk-sort-fallback.patch".git_blob
       == "1b92f9a5edf1166a345ce8ef80b2f4ea8147de25";
  # Keep test tooling outside the imported virtual environment.  The latter
  # is an immutable upstream artifact and deliberately contains only its
  # shipped runtime dependencies.  This interpreter provides the upstream
  # PyTorch test harness while loading Torch from the pinned candidate wheel.
  testPython = pkgs.python312.withPackages (ps: with ps; [
    pytest
    expecttest
    hypothesis
    numpy
    filelock
    ps."typing-extensions"
    sympy
    networkx
    jinja2
    fsspec
  ]);
in
assert (if review == null then wheelStore == expectedWheel else reviewOK);
pkgs.runCommand "gfx803-schaka101-torch-candidate-overlay" {
  nativeBuildInputs = [ pkgs.unzip pkgs.coreutils pkgs.findutils ];
} ''
  set -euo pipefail
  mkdir -p "$out/torch-site" "$out/bin" "$out/share/gfx803"
  # Cachix restores this fixed-output wheel as a single Nix store file,
  # whereas a local build artifact is a directory containing the .whl.  Both
  # forms are content-addressed by wheelStore; normalize only the lookup.
  if test -f "${wheel}"; then
    wheelFile="${wheel}"
  else
    find "${wheel}" -type f -name '*.whl' > "$TMPDIR/wheel-list"
    test "$(wc -l < "$TMPDIR/wheel-list")" -eq 1 || {
      echo "require one wheel file in the pinned wheel store" >&2
      exit 1
    }
    wheelFile="$(cat "$TMPDIR/wheel-list")"
  fi
  printf '%s  %s\n' '${selectedHash}' "$wheelFile" | sha256sum -c -
  unzip -q "$wheelFile" -d "$out/torch-site"
  test -f "$out/torch-site/torch/__init__.py"
  ${if review == null then "" else ''
    printf '%s  %s\n' '${review.hip_member_sha256}' "$out/torch-site/torch/lib/libtorch_hip.so" | sha256sum -c -
    cp ${reviewReceiptFile} "$out/share/gfx803/reviewed-build-receipt.json"
  ''} 
  test -d "${rocm}/core-10.1/lib"
  test -f "${rocm}/lib/libgfx803_sgemm_shim.so"
  test -x "${venv}/bin/python"
  ln -s "${rocm}" "$out/rocm"
  ln -s "${venv}" "$out/original-venv"
  ln -s "${wheel}" "$out/pinned-wheel"
  cat > "$out/bin/gfx803-schaka101-python" <<EOF
#!${pkgs.bash}/bin/bash
set -euo pipefail
export PYTHONNOUSERSITE=1
export PYTHONPATH="$out/torch-site"
export LD_LIBRARY_PATH="${rocm}/lib:${rocm}/core-10.1/lib"
export LD_PRELOAD="${rocm}/lib/libgfx803_sgemm_shim.so"
exec "${venv}/bin/python" "\$@"
EOF
  chmod 0555 "$out/bin/gfx803-schaka101-python"
  cat > "$out/bin/gfx803-schaka101-pytest-python" <<EOF
#!${pkgs.bash}/bin/bash
set -euo pipefail
export PYTHONNOUSERSITE=1
export PYTHONPATH="$out/torch-site:${testPython}/lib/python3.12/site-packages"
export LD_LIBRARY_PATH="${rocm}/lib:${rocm}/core-10.1/lib"
export LD_PRELOAD="${rocm}/lib/libgfx803_sgemm_shim.so"
# Keep the imported interpreter: it is the one against which the wheel's
# compiled extension modules were qualified.  testPython contributes only the
# pinned pytest/test-support modules through PYTHONPATH.
exec "${venv}/bin/python" "\$@"
EOF
  chmod 0555 "$out/bin/gfx803-schaka101-pytest-python"
  printf '%s\n' 'CANDIDATE ONLY — NOT ADMITTED FOR CACHIX RELEASE OR UNRESTRICTED TRAINING' > "$out/share/gfx803/ADMISSION"
''
