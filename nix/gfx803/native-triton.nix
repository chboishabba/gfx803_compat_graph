# Triton's LLVM/MLIR is a separate native compiler, not the ROCm SDK.
# Fixed-output input hashes and a complete offline Python build environment
# must be supplied. Source pin checked against Triton's own llvm-info.json.
{ pkgs ? import <nixpkgs> {}, sourcePlan, schakaHash, tritonHash,
  llvmRepo, llvmRev, llvmHash, buildPython, buildJobs ? 2,
  buildPythonLock ? null, buildPythonWheelhouse ? null, buildPythonArchiveLock ? null }:
let
  lib = pkgs.lib;
  plan = builtins.fromJSON (builtins.readFile sourcePlan);
  revision = "8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78";
  tritonRev = plan.sources.TRITON_REF.rev;
  valid = plan.source_repo == "Schaka/rocm-gfx803"
    && plan.source_revision == revision
    && plan.sources.TRITON_REF.repo == "triton-lang/triton"
    && builtins.match "[0-9a-f]{40}" tritonRev != null
    && builtins.match "[0-9a-f]{40}" llvmRev != null
    && builtins.match "[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+" llvmRepo != null
    && builtins.isInt buildJobs && buildJobs > 0;
  donor = pkgs.fetchgit {
    url = "https://github.com/Schaka/rocm-gfx803.git";
    rev = revision;
    hash = schakaHash;
    fetchSubmodules = false;
    leaveDotGit = false;
  };
  triton = pkgs.fetchgit {
    url = "https://github.com/triton-lang/triton.git";
    rev = tritonRev;
    hash = tritonHash;
    fetchSubmodules = true;
    leaveDotGit = false;
  };
  llvmSource = pkgs.fetchgit {
    url = "https://github.com/${llvmRepo}.git";
    rev = llvmRev;
    hash = llvmHash;
    fetchSubmodules = false;
    leaveDotGit = false;
  };
  helper = ../../scripts/gfx803_native_triton_recipe.py;
  common = with pkgs; [ bash coreutils findutils git gnugrep gnused gawk binutils python312 ];
  patchedSource = pkgs.runCommand "gfx803-triton-patched-source" {
    nativeBuildInputs = common;
  } ''
    set -euo pipefail
    export HOME="$TMPDIR"
    mkdir -p "$out/share/gfx803"
    cp -R --no-preserve=mode,ownership ${triton} "$TMPDIR/triton"
    chmod -R u+w "$TMPDIR/triton"
    git -C "$TMPDIR/triton" init -q
    export GFX803_DONOR="${donor}" GFX803_TRITON_SOURCE="$TMPDIR/triton"
    python ${helper} --donor ${donor} --triton ${triton} --llvm-repo '${llvmRepo}' \
      --llvm-rev '${llvmRev}' --out "$out/share/gfx803"
    sh "$out/share/gfx803/patch.sh" 2>&1 | tee "$out/share/gfx803/patch.log"
    rm -rf "$TMPDIR/triton/.git"
    mv "$TMPDIR/triton" "$out/source"
    printf '%s\n' '${tritonRev}' > "$out/share/gfx803/triton-revision"
    printf '%s %s\n' '${llvmRepo}' '${llvmRev}' > "$out/share/gfx803/llvm-revision"
  '';
  llvm = pkgs.runCommand "gfx803-triton-llvm-native-candidate" {
    nativeBuildInputs = common ++ (with pkgs; [ cmake ninja gcc ccache ]);
    buildInputs = with pkgs; [ zlib libxml2 ];
  } ''
    set -euo pipefail
    export HOME="$TMPDIR" CCACHE_DIR="$TMPDIR/ccache"
    export GFX803_DONOR="${donor}" GFX803_LLVM_SOURCE="${llvmSource}"
    export GFX803_LLVM_OUTPUT="$out" BUILD_PARALLEL_LEVEL=${toString buildJobs}
    mkdir -p "$out/share/gfx803"
    cp ${patchedSource}/share/gfx803/{llvm.sh,llvm-revision,source-owners.json} "$out/share/gfx803/"
    sh "$out/share/gfx803/llvm.sh" 2>&1 | tee "$out/share/gfx803/build.log"
    test -x "$out/bin/FileCheck"
    test -x "$out/bin/clang"
    test -x "$out/bin/llvm-config"
    "$out/bin/llvm-config" --version > "$out/share/gfx803/llvm-version"
    "$out/bin/llvm-config" --targets-built > "$out/share/gfx803/llvm-targets"
    grep -qw AMDGPU "$out/share/gfx803/llvm-targets"
    grep -qw NVPTX "$out/share/gfx803/llvm-targets"
    sha256sum "$out/bin/clang" "$out/bin/llvm-config" "$out/bin/FileCheck" > "$out/share/gfx803/compiler-sha256"
  '';
  wheel = pkgs.runCommand "gfx803-triton-native-wheel-candidate" {
    nativeBuildInputs = common ++ (with pkgs; [ cmake ninja clang lld ccache ]) ++ [ buildPython ];
    dontStrip = true;
    dontPatchELF = true;
  } ''
    set -euo pipefail
    export HOME="$TMPDIR" CCACHE_DIR="$TMPDIR/ccache"
    export PATH="${buildPython}/bin:$PATH"
    export CC=clang CXX=clang++
    export PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1 TRITON_OFFLINE_BUILD=1
    export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
    export CUDA_VISIBLE_DEVICES="" HIP_VISIBLE_DEVICES="" ROCR_VISIBLE_DEVICES=""
    unset PYTHONPATH PYTHONHOME LD_PRELOAD LD_AUDIT LD_LIBRARY_PATH
    mkdir -p "$out/wheels" "$out/share/gfx803"
    ${buildPython}/bin/python -c 'import sys; assert sys.version_info[:2] == (3,12)'
    ${buildPython}/bin/python ${../../scripts/gfx803_python_closure.py} --snapshot \
      ${lib.optionalString (buildPythonLock != null) "--expect ${buildPythonLock}"} \
      ${lib.optionalString (buildPythonWheelhouse != null) "--archive-dir ${buildPythonWheelhouse} --archive-out \"$out/share/gfx803/build-python-archives.json\""} \
      ${lib.optionalString (buildPythonArchiveLock != null) "--archive-lock ${buildPythonArchiveLock}"} \
      --out "$out/share/gfx803/build-python-inputs.json"
    cp -R --no-preserve=mode,ownership ${patchedSource}/source "$TMPDIR/triton"
    chmod -R u+w "$TMPDIR/triton"
    export GFX803_DONOR="${donor}" GFX803_TRITON_SOURCE="$TMPDIR/triton"
    export GFX803_LLVM_OUTPUT="${llvm}" GFX803_WHEEL_OUTPUT="$out/wheels"
    export BUILD_PARALLEL_LEVEL=${toString buildJobs}
    cp ${patchedSource}/share/gfx803/{wheel.sh,llvm-revision,triton-revision,source-owners.json,patch.log} "$out/share/gfx803/"
    sh "$out/share/gfx803/wheel.sh" 2>&1 | tee "$out/share/gfx803/build.log"
    sha256sum "$out"/wheels/*.whl > "$out/share/gfx803/wheel-sha256"
    printf '%s\n' 'source-built candidate only; no GPU or release acceptance' > "$out/share/gfx803/ADMISSION"
  '';
in
assert valid;
assert buildPythonArchiveLock == null || buildPythonWheelhouse != null;
{ inherit patchedSource llvm wheel; }
