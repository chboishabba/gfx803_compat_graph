# Schaka's original wheel recipes with private build prefix and offline inputs.
# PyTorch uses the separately reviewed patch donor; the other components
# retain the adopted source graph. No build is claimed by evaluation alone.
{ pkgs, sourcePlan, sourceHashes, buildPrefix, buildPython,
  eigenRev ? "1d8b82b0740839c0de7f1242a3585e3390ff5f33", eigenHash,
  ortExtraArchiveNames ? [], extraBuildInputs ? [], buildPythonLock ? null,
  buildPythonByComponent ? {}, buildPythonLocks ? {},
  buildPythonWheelhouses ? {}, buildPythonArchiveLocks ? {},
  buildJobs ? 2 }:
let
  lib = pkgs.lib;
  plan = builtins.fromJSON (builtins.readFile sourcePlan);
  donorRev = "8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78";
  reviewRev = "31606972555846a3d5ba15fc4abcc1d01cb09ef7";
  torchRev = "d70fd61bab718a3d49b053efa8058efc0566b2b0";
  fetch = repo: rev: hash: submodules: keepGit: pkgs.fetchgit {
    url = "https://github.com/${repo}.git";
    inherit rev hash;
    fetchSubmodules = submodules;
    leaveDotGit = keepGit;
  };
  donor = fetch "Schaka/rocm-gfx803" donorRev sourceHashes.schaka false false;
  review = fetch "Schaka/rocm-gfx803" reviewRev sourceHashes.review false false;
  repos = {
    pytorch = [ "PYTORCH_REF" "ROCm/pytorch" ];
    torchvision = [ "TORCHVISION_REF" "pytorch/vision" ];
    torchaudio = [ "TORCHAUDIO_REF" "ROCm/audio" ];
    ort = [ "ORT_VERSION" "microsoft/onnxruntime" ];
  };
  source = component:
    if component == "vllm" then "${donor}/vllm"
    else let
      key = builtins.elemAt repos.${component} 0;
      repo = builtins.elemAt repos.${component} 1;
      pin = plan.sources.${key};
    in assert pin.repo == repo;
       assert builtins.match "[0-9a-f]{40}" pin.rev != null;
       fetch repo pin.rev sourceHashes.${component} true (component == "pytorch");
  eigen = pkgs.fetchgit {
    url = "https://gitlab.com/libeigen/eigen.git";
    rev = eigenRev;
    hash = eigenHash;
    fetchSubmodules = false;
    leaveDotGit = false;
  };
  helper = ../../scripts/gfx803_native_framework_recipe.py;
  ortMirror = import ./native-ort-mirror.nix {
    inherit pkgs sourcePlan;
    extraNames = ortExtraArchiveNames;
  };
  valid = plan.source_repo == "Schaka/rocm-gfx803"
    && plan.source_revision == donorRev
    && plan.sources.PYTORCH_REF.rev == torchRev
    && eigenRev == "1d8b82b0740839c0de7f1242a3585e3390ff5f33"
    && lib.all (k: lib.elem k [ "pytorch" "torchvision" "torchaudio" "ort" "vllm" ]) (builtins.attrNames buildPythonByComponent)
    && lib.all (k: lib.elem k [ "pytorch" "torchvision" "torchaudio" "ort" "vllm" ]) (builtins.attrNames buildPythonLocks)
    && lib.all (k: lib.elem k [ "pytorch" "torchvision" "torchaudio" "ort" "vllm" ]) (builtins.attrNames buildPythonWheelhouses)
    && lib.all (k: builtins.hasAttr k buildPythonWheelhouses) (builtins.attrNames buildPythonArchiveLocks)
    && builtins.isInt buildJobs && buildJobs > 0;

  mk = component: torch:
    let recipeDonor = if component == "pytorch" then review else donor;
        src = source component;
        needsTorch = torch != null;
        selectedPython = buildPythonByComponent.${component} or buildPython;
        selectedLock = buildPythonLocks.${component} or buildPythonLock;
        wheelhouse = buildPythonWheelhouses.${component} or null;
        archiveLock = buildPythonArchiveLocks.${component} or null;
    in pkgs.runCommand "gfx803-${component}-native-wheel-candidate" {
      nativeBuildInputs = (with pkgs; [ bash coreutils findutils git gnugrep gnused gawk
        patch cmake ninja gnumake ccache pkg-config binutils stdenv.cc ]) ++ [ selectedPython ];
      buildInputs = (with pkgs; [ openblas libdrm libjpeg libpng freetype ffmpeg libsndfile protobuf ])
        ++ extraBuildInputs;
      dontStrip = true;
      dontPatchELF = true;
    } ''
      set -euo pipefail
      export HOME="$TMPDIR" CCACHE_DIR="$TMPDIR/ccache"
      export PATH="${selectedPython}/bin:$PATH"
      export PYTHONNOUSERSITE=1 PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1
      export PYTHONDONTWRITEBYTECODE=1
      export CUDA_VISIBLE_DEVICES="" HIP_VISIBLE_DEVICES="" ROCR_VISIBLE_DEVICES=""
      export ROCM_ARCH=gfx803 PYTORCH_ROCM_ARCH=gfx803 BUILD_PARALLEL_LEVEL=${toString buildJobs}
      export MAX_JOBS="$BUILD_PARALLEL_LEVEL" TENSOR_TOPK_OPT_LEVEL=-O0
      export CMAKE_POLICY_VERSION_MINIMUM=3.5
      unset LD_PRELOAD LD_AUDIT LD_LIBRARY_PATH PYTHONPATH
      python3 -c 'import sys; assert sys.version_info[:2] == (3,12)'
      mkdir -p "$out/wheels" "$out/share/gfx803"
      ${selectedPython}/bin/python ${../../scripts/gfx803_python_closure.py} --snapshot \
        ${lib.optionalString (selectedLock != null) "--expect ${selectedLock}"} \
        ${lib.optionalString (wheelhouse != null) "--archive-dir ${wheelhouse} --archive-out \"$out/share/gfx803/build-python-archives.json\""} \
        ${lib.optionalString (archiveLock != null) "--archive-lock ${archiveLock}"} \
        --out "$out/share/gfx803/build-python-inputs.json"
      cp -R --no-preserve=mode,ownership "${src}" "$TMPDIR/source"
      chmod -R u+w "$TMPDIR/source"
      # A private prefix permits the original per-file clang++ wrapper and
      # ORT's flatbuffers removal without touching any published store input.
      cp -R --no-preserve=mode,ownership "${buildPrefix}" "$TMPDIR/rocm"
      chmod -R u+w "$TMPDIR/rocm"
      export GFX803_SOURCE="$TMPDIR/source" GFX803_DONOR="${recipeDonor}"
      export GFX803_BUILD_PREFIX="$TMPDIR/rocm" GFX803_WHEELS="$out/wheels"
      export GFX803_KERNELS="$out/kernels"
      export ROCM_HOME="$GFX803_BUILD_PREFIX" ROCM_PATH="$GFX803_BUILD_PREFIX" HIP_PATH="$GFX803_BUILD_PREFIX"
      export HIP_CLANG_PATH="$GFX803_BUILD_PREFIX/lib/llvm/bin"
      export CMAKE_PREFIX_PATH="$GFX803_BUILD_PREFIX"
      export PATH="$GFX803_BUILD_PREFIX/bin:$HIP_CLANG_PATH:$PATH"
      ${pkgs.python312}/bin/python ${helper} stage --component ${component} \
        --donor "${recipeDonor}" --out "$out/share/gfx803"
      ${lib.optionalString needsTorch ''
        # Install exactly the selected native wheel for source builds.
        # No pip resolution or generic PyPI torch substitution.
        python3 -m pip install --no-index --no-deps --target "$TMPDIR/torch-site" "${torch}"/wheels/torch-*.whl
        export PYTHONPATH="$TMPDIR/torch-site"
      ''}
      (
        export LD_LIBRARY_PATH="$GFX803_BUILD_PREFIX/lib${lib.optionalString needsTorch ":$TMPDIR/torch-site/torch/lib"}"
        case "${component}" in
          pytorch)
            test "$(git -C "$GFX803_SOURCE" rev-parse HEAD)" = "${torchRev}"
            for name in gfx803-c10-warp-size-wave64 gfx803-int8-gemm-rocblas gfx803-topk-sort-fallback; do
              bash "$GFX803_DONOR/patches/pytorch/apply-$name.sh" "$GFX803_SOURCE"
            done
            (cd "$GFX803_SOURCE"; python3 tools/amd_build/build_amd.py)
            sh "$out/share/gfx803/build.sh"
            ;;
          torchvision) sh "$out/share/gfx803/build.sh" "$GFX803_SOURCE" ;;
          torchaudio) USE_FFMPEG=1 sh "$out/share/gfx803/build.sh" "$GFX803_SOURCE" ;;
          ort)
            # Original donor removes incompatible ROCm flatbuffers.
            rm -rf "$GFX803_BUILD_PREFIX/include/flatbuffers" \
              "$GFX803_BUILD_PREFIX/lib/cmake/flatbuffers"
            rm -f "$GFX803_BUILD_PREFIX/lib/libflatbuffers.a" "$GFX803_BUILD_PREFIX/lib/pkgconfig/flatbuffers.pc"
            export GFX803_EIGEN_REV="${eigenRev}" GFX803_EIGEN_SOURCE="${eigen}"
            ${pkgs.python312}/bin/python ${../../scripts/gfx803_ort_offline.py} \
              --deps "$GFX803_SOURCE/cmake/deps.txt" --inventory ${./ort-dependency-inputs.json} --mirror "${ortMirror}"
            sh "$out/share/gfx803/build.sh"
            ;;
          vllm) sh "$out/share/gfx803/build.sh" ;;
          *) exit 1 ;;
        esac
      ) 2>&1 | tee "$out/share/gfx803/build.log"
      if [ "${component}" = pytorch ]; then
        grep -Fq 'gfx803-topk-sort-fallback.patch applied and verified' "$out/share/gfx803/build.log"
        grep -Eq 'PyTorch build: arch gfx803, .*TensorTopK at -O0' "$out/share/gfx803/build.log"
      fi
      ${pkgs.python312}/bin/python ${helper} audit --component ${component} --out "$out"
      printf '%s\n' 'candidate-only; no GPU qualification or release' > "$out/share/gfx803/ADMISSION"
    '';
  pytorch = mk "pytorch" null;
in
assert valid;
{
  inherit pytorch;
  torchvision = mk "torchvision" pytorch;
  torchaudio = mk "torchaudio" pytorch;
  ort = mk "ort" null;
  vllm = mk "vllm" pytorch;
}
