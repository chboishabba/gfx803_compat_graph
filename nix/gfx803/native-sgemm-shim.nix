# Original Schaka source component against the imported coherent 10.1 SDK.
# No GPU work, no modification of the published candidate, no host ROCm fallback.
{ pkgs ? import <nixpkgs> {}, rocmStore, schakaSource,
  nativeBlas ? null, nativeRuntime ? null, nativeCompilerRoot ? null }:
let
  rocm = if nativeCompilerRoot != null then nativeCompilerRoot else if builtins.match "/nix/store/[0-9a-z]{32}-[A-Za-z0-9+._?=-]+" rocmStore == null
    then throw "expected immutable ROCm store root"
    else builtins.storePath rocmStore;
  prefix = "${rocm}/core-10.1";
  native = nativeBlas != null && nativeRuntime != null;
  blas = if native then nativeBlas else prefix;
  runtime = if native then nativeRuntime else prefix;
  ldPaths = if native then "${nativeBlas}/lib:${nativeRuntime}/lib:${rocm}/lib:${prefix}/lib"
            else "${rocm}/lib:${prefix}/lib";
  ownerPaths = [
    "scripts/build/sgemm-shim.sh"
    "patches/rocblas/sgemm-shim/sgemm_shim.cpp"
    "patches/rocblas/sgemm-shim/gfx803_gemm_lib.hip"
    "patches/rocblas/sgemm-shim/gfx803_sgemm.h"
  ];
  # For local input, only these four files enter the store. For the factory's
  # fixed-output donor, retain its dependency context without IFD.
  files = builtins.listToAttrs (map (path: {
    name = path;
    value = if pkgs.lib.isDerivation schakaSource then "${schakaSource}/${path}" else builtins.path {
      path = schakaSource + "/" + path;
      name = baseNameOf path;
    };
  }) ownerPaths);
  sourceMap = pkgs.writeText "gfx803-sgemm-source-map.json" (builtins.toJSON files);
  helper = ../../scripts/gfx803_native_shim_recipe.py;
in
assert (nativeBlas == null) == (nativeRuntime == null);
pkgs.runCommand "gfx803-sgemm-shim-native-candidate" {
  nativeBuildInputs = [ pkgs.python312 pkgs.binutils pkgs.coreutils
    pkgs.gnugrep pkgs.glibc.bin pkgs.perl pkgs.stdenv.cc ];
  dontStrip = true;
  dontPatchELF = true;
} ''
  set -euo pipefail
  mkdir -p "$out/lib" "$out/share/gfx803"
  src="$TMPDIR/schaka-shim"
  ${pkgs.python312}/bin/python ${helper} stage --source-map ${sourceMap} --out "$src" ${pkgs.lib.optionalString native "--native"}
  cp "$src/source-owners.json" "$out/share/gfx803/source-owners.json"
  cp "$src/build.sh" "$out/share/gfx803/relocated-build.sh"

  export ROCM_PATH="${prefix}" HIP_PATH="${runtime}"
  export GFX803_NATIVE_BLAS="${blas}" GFX803_NATIVE_RUNTIME="${runtime}"
  export GFX803_SHIM_SOURCE="$src"
  export GFX803_SHIM_OUTPUT="$out/lib/libgfx803_sgemm_shim.so"
  export GFX803_HIPCC="$(${pkgs.python312}/bin/python ${helper} tool --rocm-root "${rocm}" core-10.1/bin/hipcc bin/hipcc)"
  clang="$(${pkgs.python312}/bin/python ${helper} tool --rocm-root "${rocm}" core-10.1/llvm/bin/clang++ llvm/bin/clang++ core-10.1/lib/llvm/bin/clang++)"
  export HIP_CLANG_PATH="$(dirname "$clang")"
  test -f "$GFX803_NATIVE_BLAS/include/rocblas/rocblas.h"
  test -f "$GFX803_NATIVE_RUNTIME/include/hip/hip_runtime.h"
  test -f "$GFX803_NATIVE_BLAS/lib/librocblas.so"
  unset LD_PRELOAD LD_AUDIT LD_LIBRARY_PATH PYTHONPATH
  export ROCM_ARCH=gfx803
  # Scope imported runtime search paths to the original build and loader audit,
  # not the Python receipt writer or the other Nix host-side tools.
  (
    export LD_LIBRARY_PATH="${ldPaths}"
    export PATH="$ROCM_PATH/bin:$HIP_CLANG_PATH:$PATH"
    # Preserve the original grep pipeline behavior in the POSIX sh recipe.
    ${pkgs.bash}/bin/sh "$src/build.sh"
  ) 2>&1 | tee "$out/share/gfx803/build.log"
  test -s "$GFX803_SHIM_OUTPUT"
  ${pkgs.binutils}/bin/readelf -d "$GFX803_SHIM_OUTPUT" > "$out/share/gfx803/dynamic.txt"
  LD_LIBRARY_PATH="${ldPaths}" \
    ${pkgs.glibc.bin}/bin/ldd "$GFX803_SHIM_OUTPUT" > "$out/share/gfx803/ldd.txt"
  ${pkgs.python312}/bin/python ${helper} audit --out "$out" --rocm-root "${rocm}" --compiler "$GFX803_HIPCC" ${pkgs.lib.optionalString (nativeCompilerRoot != null) "--native-compiler"} ${pkgs.lib.optionalString native "--native-blas ${blas} --native-runtime ${runtime}"}
''
