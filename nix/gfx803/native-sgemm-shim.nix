# Original Schaka source component against the imported coherent 10.1 SDK.
# No GPU work, no modification of the published candidate, no host ROCm fallback.
{ pkgs ? import <nixpkgs> {}, rocmStore, schakaSource }:
let
  rocm = if builtins.match "/nix/store/[0-9a-z]{32}-[A-Za-z0-9+._?=-]+" rocmStore == null
    then throw "expected immutable ROCm store root"
    else builtins.storePath rocmStore;
  prefix = "${rocm}/core-10.1";
  ownerPaths = [
    "scripts/build/sgemm-shim.sh"
    "patches/rocblas/sgemm-shim/sgemm_shim.cpp"
    "patches/rocblas/sgemm-shim/gfx803_gemm_lib.hip"
    "patches/rocblas/sgemm-shim/gfx803_sgemm.h"
  ];
  # Only these four files affect this derivation, not the entire upstream tree.
  files = builtins.listToAttrs (map (path: {
    name = path;
    value = builtins.path {
      path = schakaSource + "/" + path;
      name = baseNameOf path;
    };
  }) ownerPaths);
  sourceMap = pkgs.writeText "gfx803-sgemm-source-map.json" (builtins.toJSON files);
  helper = ../../scripts/gfx803_native_shim_recipe.py;
in pkgs.runCommand "gfx803-sgemm-shim-native-candidate" {
  nativeBuildInputs = [ pkgs.python312 pkgs.binutils pkgs.coreutils
    pkgs.gnugrep pkgs.glibc.bin pkgs.perl pkgs.stdenv.cc ];
  dontStrip = true;
  dontPatchELF = true;
} ''
  set -euo pipefail
  mkdir -p "$out/lib" "$out/share/gfx803"
  src="$TMPDIR/schaka-shim"
  python ${helper} stage --source-map ${sourceMap} --out "$src"
  cp "$src/source-owners.json" "$out/share/gfx803/source-owners.json"
  cp "$src/build.sh" "$out/share/gfx803/relocated-build.sh"

  export ROCM_PATH="${prefix}" HIP_PATH="${prefix}"
  export GFX803_SHIM_SOURCE="$src"
  export GFX803_SHIM_OUTPUT="$out/lib/libgfx803_sgemm_shim.so"
  export GFX803_HIPCC="$(python ${helper} tool --rocm-root "${rocm}" core-10.1/bin/hipcc bin/hipcc)"
  clang="$(python ${helper} tool --rocm-root "${rocm}" core-10.1/llvm/bin/clang++ llvm/bin/clang++ core-10.1/lib/llvm/bin/clang++)"
  export HIP_CLANG_PATH="$(dirname "$clang")"
  test -f "$ROCM_PATH/include/rocblas/rocblas.h"
  test -f "$ROCM_PATH/include/hip/hip_runtime.h"
  test -f "$ROCM_PATH/lib/librocblas.so"
  unset LD_PRELOAD LD_AUDIT PYTHONPATH
  export LD_LIBRARY_PATH="${rocm}/lib:${prefix}/lib"
  export ROCM_ARCH=gfx803
  export PATH="$ROCM_PATH/bin:$HIP_CLANG_PATH:$PATH"

  # The upstream script's grep pipelines intentionally retain POSIX sh semantics.
  ${pkgs.bash}/bin/sh "$src/build.sh" 2>&1 | tee "$out/share/gfx803/build.log"
  test -s "$GFX803_SHIM_OUTPUT"
  readelf -d "$GFX803_SHIM_OUTPUT" > "$out/share/gfx803/dynamic.txt"
  ldd "$GFX803_SHIM_OUTPUT" > "$out/share/gfx803/ldd.txt"
  python ${helper} audit --out "$out" --rocm-root "${rocm}" --compiler "$GFX803_HIPCC"
''
