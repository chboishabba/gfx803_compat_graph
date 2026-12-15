# Genuine TheRock-pinned header/config owner. The gfx942 configure target is
# the donor's unsupported-target metadata fallback, not gfx803 kernel support.
{ pkgs, sourceHash, compilerRoot, nativeRuntime, buildJobs ? 2 }:
let
  pin = (builtins.fromJSON (builtins.readFile ./native-sdk-sources.json)).sources.libhipcxx;
  src = pkgs.fetchgit {
    url = "https://github.com/${pin.repo}.git";
    rev = pin.rev;
    hash = sourceHash;
    fetchSubmodules = false;
    leaveDotGit = false;
  };
  view = import ./native-prefix.nix {
    inherit pkgs;
    bootstrapPrefix = "${compilerRoot}/core-10.1";
    components.runtime = nativeRuntime;
  };
in pkgs.runCommand "gfx803-libhipcxx-header-candidate" {
  nativeBuildInputs = with pkgs; [ cmake ninja git python312 stdenv.cc ];
  buildInputs = [ nativeRuntime ];
  dontStrip = true;
  dontPatchELF = true;
} ''
  set -euo pipefail
  export HOME="$TMPDIR" ROCM_PATH="${view}" HIP_PATH="${view}"
  export HIP_PLATFORM=amd HIP_CLANG_PATH="${view}/llvm/bin"
  export PATH="${view}/bin:$HIP_CLANG_PATH:$PATH"
  export CC="${view}/llvm/bin/clang" CXX="${view}/llvm/bin/clang++"
  export HIP_VISIBLE_DEVICES="" ROCR_VISIBLE_DEVICES="" CUDA_VISIBLE_DEVICES=""
  test "$(git hash-object ${src}/CMakeLists.txt)" = "${pin.cmake_blob}"
  test "$(git hash-object ${src}/cmake/libhipcxxInstallRules.cmake)" = "${pin.install_rules_blob}"
  cp -R --no-preserve=mode,ownership ${src} "$TMPDIR/source"
  chmod -R u+w "$TMPDIR/source"
  cmake -S "$TMPDIR/source" -B "$TMPDIR/build" -G Ninja \
    -DCMAKE_INSTALL_PREFIX="$out" -DCMAKE_INSTALL_LIBDIR=lib \
    "-DCMAKE_PREFIX_PATH=${view}" "-DROCM_PATH=${view}" \
    "-DCMAKE_HIP_COMPILER=${view}/llvm/bin/clang++" \
    -DCMAKE_HIP_ARCHITECTURES=gfx942 -DAMDGPU_TARGETS=gfx942 -DGPU_TARGETS=gfx942 \
    -DCMAKE_CXX_STANDARD=17 -DLIBHIPCXX_COPY_TO_BUILD=ON \
    -DLIBHIPCXX_INSTALL_INCLUDE_SUBDIR=hipccl \
    -Dlibhipcxx_ENABLE_INSTALL_RULES=ON -Dlibhipcxx_ENABLE_CODEGEN=OFF \
    -Dlibhipcxx_ENABLE_CMAKE_TESTS=OFF -DLIBCUDACXX_ENABLE_LIBCUDACXX_TESTS=OFF \
    -DBUILD_TESTING=OFF -DDEPENDENCIES_FORCE_DOWNLOAD=OFF \
    -DFETCHCONTENT_FULLY_DISCONNECTED=ON
  cmake --build "$TMPDIR/build" -j${toString buildJobs}
  cmake --install "$TMPDIR/build"
  test -f "$out/include/hipccl/hip/std/atomic"
  test -f "$out/lib/cmake/libhipcxx/libhipcxx-config.cmake"
  mkdir -p "$out/share/gfx803"
  printf '%s\n' '${pin.rev}' > "$out/share/gfx803/upstream-revision"
  printf '%s\n' 'header/config candidate only; no gfx803 device qualification' > "$out/share/gfx803/ADMISSION"
''
