# Native MIGraphX build over selected component outputs.
# rbuild/cget acquisition is deliberately replaced by an explicit offline
# dependency prefix; the original Schaka CMake flags are preserved.
{ pkgs, patchedSource, sourcePlan, schakaHash, buildPrefix,
  dependencyPrefix, dependencyLock, buildPython, buildJobs ? 2 }:
let
  plan = builtins.fromJSON (builtins.readFile sourcePlan);
  revision = "8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78";
  donor = pkgs.fetchgit {
    url = "https://github.com/Schaka/rocm-gfx803.git";
    rev = revision;
    hash = schakaHash;
  };
  lock = builtins.fromJSON (builtins.readFile dependencyLock);
in
assert plan.source_revision == revision;
assert lock.schema == "gfx803.migraphx-offline-dependencies.v1";
assert lock.migraphx_revision == plan.sources.MIGRAPHX_REF.rev;
assert lock.dependency_prefix == toString dependencyPrefix;
assert builtins.match "[0-9a-f]{64}" lock.filtered_requirements_sha256 != null;
assert builtins.isInt buildJobs && buildJobs > 0;
pkgs.runCommand "gfx803-migraphx-native-candidate" {
  nativeBuildInputs = (with pkgs; [ bash coreutils gnugrep git cmake ninja ccache pkg-config binutils ]) ++ [ buildPython ];
  dontStrip = true;
  dontPatchELF = true;
} ''
  set -euo pipefail
  export HOME="$TMPDIR" CCACHE_DIR="$TMPDIR/ccache"
  export PATH="${buildPython}/bin:${buildPrefix}/bin:$PATH"
  export ROCM_PATH="${buildPrefix}" HIP_PATH="${buildPrefix}"
  export PYTHONNOUSERSITE=1 PIP_NO_INDEX=1 CMAKE_POLICY_VERSION_MINIMUM=3.5
  unset LD_PRELOAD LD_AUDIT LD_LIBRARY_PATH PYTHONPATH
  mkdir -p "$out/share/gfx803"
  cp -R --no-preserve=mode,ownership ${patchedSource}/source "$TMPDIR/source"
  chmod -R u+w "$TMPDIR/source"
  cp ${patchedSource}/share/gfx803/{source-owners.json,patch.log,upstream-revision} "$out/share/gfx803/"
  cp ${dependencyLock} "$out/share/gfx803/dependency-lock.json"
  # The patch stage already removes these unsupported requirements.
  if grep -qi 'composable_kernel\|rocmlir' "$TMPDIR/source/requirements.txt"; then exit 1; fi
  printf '%s  %s\n' '${lock.filtered_requirements_sha256}' "$TMPDIR/source/requirements.txt" | sha256sum -c -
  python3 -c 'import sys; assert sys.version_info[:2] == (3,12)'
  ulimit -s unlimited
  (
    export LD_LIBRARY_PATH="${buildPrefix}/lib"
    cmake -S "$TMPDIR/source" -B "$TMPDIR/build" -G Ninja \
      -DCMAKE_CXX_COMPILER="${buildPrefix}/llvm/bin/clang++" \
      -DCMAKE_C_COMPILER="${buildPrefix}/llvm/bin/clang" \
      "-DCMAKE_PREFIX_PATH=${dependencyPrefix};${buildPrefix}" \
      -DFETCHCONTENT_FULLY_DISCONNECTED=ON \
      -DGPU_TARGETS=gfx803 -DCMAKE_INSTALL_PREFIX="$out" \
      -DCMAKE_BUILD_TYPE=Release \
      -DMIGRAPHX_ENABLE_PYTHON=On \
      -DPython3_EXECUTABLE="${buildPython}/bin/python3" \
      -DPYTHON_DISABLE_VERSIONS=3.14 \
      -DMIGRAPHX_USE_COMPOSABLEKERNEL=Off \
      -DMIGRAPHX_ENABLE_MLIR=Off \
      -DMIGRAPHX_USE_HIPBLASLT=Off \
      -DMIGRAPHX_USE_ROCBLAS=On \
      -DMIGRAPHX_USE_MIOPEN=On \
      -DBUILD_TESTING=Off \
      -DCMAKE_C_COMPILER_LAUNCHER=ccache \
      -DCMAKE_CXX_COMPILER_LAUNCHER=ccache \
      "-DCMAKE_C_FLAGS=-I${donor}/patches/migraphx/mlir-stub" \
      "-DCMAKE_CXX_FLAGS=-I${donor}/patches/migraphx/mlir-stub"
    cmake --build "$TMPDIR/build" -j${toString buildJobs}
    cmake --install "$TMPDIR/build"
  ) 2>&1 | tee "$out/share/gfx803/build.log"
  find "$out" -name 'migraphx.cpython-312-*.so' -type f > "$TMPDIR/modules"
  test "$(wc -l < "$TMPDIR/modules")" -eq 1
  test -f "$out/lib/libmigraphx.so"
  readelf -d "$out/lib/libmigraphx.so" > "$out/share/gfx803/dynamic.txt"
  LD_LIBRARY_PATH="$out/lib:${buildPrefix}/lib" \
    ${pkgs.glibc.bin}/bin/ldd "$(cat "$TMPDIR/modules")" > "$out/share/gfx803/ldd.txt"
  if grep -q 'not found' "$out/share/gfx803/ldd.txt"; then exit 1; fi
  printf '%s\n' '${plan.sources.MIGRAPHX_REF.rev}' > "$out/migraphx-version.txt"
  sha256sum "$out/lib/libmigraphx.so" "$(cat "$TMPDIR/modules")" > "$out/share/gfx803/artifacts.sha256"
  printf '%s\n' 'native candidate; imported compiler SDK; no GPU or release admission' > "$out/share/gfx803/ADMISSION"
''
