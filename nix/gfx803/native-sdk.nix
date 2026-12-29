# Prospective source-native ROCm compiler SDK. NOT the proven source of the
# imported base image. Keep separate from Triton's unrelated LLVM build.
# Selected HIP compiler subset, not a full TheRock distro build.
{ pkgs, sourceHashes, buildJobs ? 2 }:
let
  lock = builtins.fromJSON (builtins.readFile ./native-sdk-sources.json);
  fetch = name: pkgs.fetchgit {
    url = "https://github.com/${lock.sources.${name}.repo}.git";
    rev = lock.sources.${name}.rev;
    hash = sourceHashes.${name};
    fetchSubmodules = false;
    leaveDotGit = false;
  };
  llvmSource = fetch "llvm";
  spirv = fetch "spirv";
  cmakeSource = fetch "rocmCmake";
  systems = fetch "systems";
  rocmCmake = pkgs.runCommand "gfx803-rocm-cmake-native" {
    nativeBuildInputs = [ pkgs.cmake pkgs.ninja ];
  } ''
    cmake -S ${cmakeSource} -B "$TMPDIR/build" -G Ninja \
      -DCMAKE_INSTALL_PREFIX="$out" -DBUILD_TESTING=OFF
    cmake --build "$TMPDIR/build"
    cmake --install "$TMPDIR/build"
  '';
  # AMD LLVM and device libraries are built together from the same owner,
  # as in TheRock. The selected subset omits Flang and OpenMP/offload host
  # runtimes; exact complete distro configuration remains a separate gate.
  llvm = pkgs.runCommand "gfx803-rocm-llvm-device-libs-native-candidate" {
    nativeBuildInputs = with pkgs; [ cmake ninja python312 git stdenv.cc binutils perl ];
    buildInputs = with pkgs; [ zlib zstd ncurses libedit libffi rocmCmake ];
    dontStrip = true;
  } ''
    set -euo pipefail
    export HOME="$TMPDIR"
    mkdir -p "$out/share/gfx803"
    grep -Fq '"803|8003"' ${llvmSource}/amd/device-libs/oclc/CMakeLists.txt
    cmake -S ${llvmSource}/llvm -B "$TMPDIR/build" -G Ninja \
      -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$out" \
      -DCMAKE_PREFIX_PATH=${rocmCmake} \
      -DBUILD_SHARED_LIBS=OFF -DLLVM_BUILD_LLVM_DYLIB=ON -DLLVM_LINK_LLVM_DYLIB=ON \
      "-DLLVM_ENABLE_PROJECTS=clang;lld;clang-tools-extra" \
      "-DLLVM_ENABLE_RUNTIMES=compiler-rt;libunwind;libcxx;libcxxabi" \
      "-DLLVM_TARGETS_TO_BUILD=AMDGPU;Native;SPIRV" \
      "-DLLVM_EXTERNAL_PROJECTS=rocm-device-libs;spirv-llvm-translator" \
      -DLLVM_EXTERNAL_ROCM_DEVICE_LIBS_SOURCE_DIR=${llvmSource}/amd/device-libs \
      -DLLVM_EXTERNAL_SPIRV_LLVM_TRANSLATOR_SOURCE_DIR=${spirv} \
      -DLLVM_FORCE_VC_REVISION=${lock.sources.llvm.rev} \
      -DLLVM_FORCE_VC_REPOSITORY=https://github.com/ROCm/llvm-project.git \
      -DLLVM_APPEND_VC_REV=ON -DLLVM_INCLUDE_TESTS=OFF -DLLVM_INCLUDE_BENCHMARKS=OFF \
      -DLLVM_BUILD_EXAMPLES=OFF -DLLVM_ENABLE_ZLIB=FORCE_ON -DLLVM_ENABLE_Z3_SOLVER=OFF \
      -DLLVM_ENABLE_LIBXML2=OFF -DLLVM_ENABLE_PEDANTIC=OFF \
      -DLLVM_ENABLE_PER_TARGET_RUNTIME_DIR=OFF -DLLVM_INSTALL_TOOLCHAIN_ONLY=OFF \
      -DCLANG_ENABLE_AMDCLANG=ON -DCLANG_DEFAULT_LINKER=lld \
      -DCLANG_DEFAULT_RTLIB=compiler-rt -DCLANG_DEFAULT_UNWINDLIB=libgcc \
      -DCLANG_ENABLE_ARCMT=OFF -DCLANG_ENABLE_STATIC_ANALYZER=OFF \
      -DCLANG_ENABLE_CLANGD=OFF -DLIBCXX_ENABLE_SHARED=OFF -DLIBCXX_ENABLE_STATIC=ON \
      -DLIBCXXABI_ENABLE_SHARED=OFF -DLIBCXXABI_ENABLE_STATIC=ON \
      -DSANITIZER_AMDGPU=ON \
      -DSANITIZER_HSA_INCLUDE_PATH=${systems}/projects/rocr-runtime/runtime/hsa-runtime/inc \
      -DSANITIZER_COMGR_INCLUDE_PATH=${llvmSource}/amd/comgr/include \
      -DROCM_DEVICE_LIBS_BITCODE_INSTALL_LOC_CLANG_RESOURCE_DIR=ON \
      -DLLVM_PARALLEL_LINK_JOBS=1
    cmake --build "$TMPDIR/build" -j${toString buildJobs} 2>&1 | tee "$out/share/gfx803/build.log"
    cmake --install "$TMPDIR/build"
    "$out/bin/clang" --version > "$out/share/gfx803/clang-version"
    "$out/bin/llvm-config" --targets-built > "$out/share/gfx803/targets"
    grep -qw AMDGPU "$out/share/gfx803/targets"
    find "$out" -type f -name oclc_isa_version_803.bc > "$TMPDIR/bitcode"
    test "$(wc -l < "$TMPDIR/bitcode")" -eq 1
    bitcodeDir="$(dirname "$(cat "$TMPDIR/bitcode")")"
    for name in oclc_isa_version_803 ocml ockl; do
      test -s "$bitcodeDir/$name.bc"
      "$out/bin/llvm-dis" "$bitcodeDir/$name.bc" -o /dev/null
    done
    printf '%s\n' '__kernel void smoke(__global float *p) { p[get_global_id(0)] = sin(p[get_global_id(0)]); }' > "$TMPDIR/smoke.cl"
    "$out/bin/clang" --target=amdgcn-amd-amdhsa -mcpu=gfx803 -x cl -cl-std=CL2.0 \
      --rocm-device-lib-path="$bitcodeDir" -c "$TMPDIR/smoke.cl" -o "$out/share/gfx803/smoke.o"
    "$out/bin/llvm-readobj" --file-headers "$out/share/gfx803/smoke.o" > "$out/share/gfx803/smoke-elf.txt"
    grep -i gfx803 "$out/share/gfx803/smoke-elf.txt"
  '';
  comgr = pkgs.runCommand "gfx803-rocm-comgr-native-candidate" {
    nativeBuildInputs = with pkgs; [ cmake ninja python312 git stdenv.cc ];
    buildInputs = [ llvm rocmCmake pkgs.zstd pkgs.zlib ];
  } ''
    set -euo pipefail
    cmake -S ${llvmSource}/amd/comgr -B "$TMPDIR/build" -G Ninja \
      "-DCMAKE_PREFIX_PATH=${llvm};${rocmCmake}" -DCMAKE_INSTALL_PREFIX="$out" \
      -DCMAKE_BUILD_TYPE=Release -DCOMGR_STATIC_LLVM=ON -DBUILD_TESTING=OFF \
      -DTHEROCK_BUILD_COMGR_TESTS=OFF -DLLVM_VERSION_SUFFIX=-rocm10 -DLLVM_ENABLE_SYMBOL_VERSIONING=ON
    cmake --build "$TMPDIR/build" -j${toString buildJobs}
    cmake --install "$TMPDIR/build"
    test -f "$out/lib/libamd_comgr.so"
  '';
  hipcc = pkgs.runCommand "gfx803-hipcc-native-candidate" {
    nativeBuildInputs = with pkgs; [ cmake ninja stdenv.cc ];
    buildInputs = [ rocmCmake llvm ];
  } ''
    set -euo pipefail
    cmake -S ${llvmSource}/amd/hipcc -B "$TMPDIR/build" -G Ninja \
      -DCMAKE_INSTALL_PREFIX="$out" -DCMAKE_BUILD_TYPE=Release \
      -DHIPCC_BACKWARD_COMPATIBILITY=OFF
    cmake --build "$TMPDIR/build" -j${toString buildJobs}
    cmake --install "$TMPDIR/build"
    test -x "$out/bin/hipcc"
    test -x "$out/bin/hipconfig"
  '';
  hipifySource = fetch "hipify";
  hipify = pkgs.runCommand "gfx803-hipify-native-candidate" {
    nativeBuildInputs = with pkgs; [ cmake ninja git python312 perl stdenv.cc ];
    buildInputs = [ llvm rocmCmake ];
    dontStrip = true;
  } ''
    set -euo pipefail
    test "$(git hash-object ${hipifySource}/CMakeLists.txt)" = "${lock.sources.hipify.cmake_blob}"
    cmake -S ${hipifySource} -B "$TMPDIR/build" -G Ninja \
      -DCMAKE_INSTALL_PREFIX="$out" -DCMAKE_BUILD_TYPE=Release \
      "-DCMAKE_PREFIX_PATH=${llvm};${rocmCmake}" \
      -DHIPIFY_INSTALL_CLANG_HEADERS=OFF -DHIPIFY_CLANG_TESTS=OFF \
      -DHIPIFY_CLANG_TESTS_ONLY=OFF -DFETCHCONTENT_FULLY_DISCONNECTED=ON
    cmake --build "$TMPDIR/build" -j${toString buildJobs}
    cmake --install "$TMPDIR/build"
    test -x "$out/bin/hipify-clang"
    test -x "$out/bin/hipify-perl"
    "$out/bin/hipify-clang" --version
  '';
  candidate = pkgs.runCommand "gfx803-rocm-compiler-sdk-native-candidate" {
    nativeBuildInputs = [ pkgs.coreutils pkgs.findutils ];
    dontStrip = true;
    dontPatchELF = true;
  } ''
    set -euo pipefail
    core="$out/core-10.1"
    mkdir -p "$core/lib/llvm" "$core/bin" "$out/share/gfx803"
    # Materialize the selected compiler owners only. No imported SDK overlay.
    # CMake package configs and COMGR headers are part of the compiler input,
    # not optional metadata. The original component outputs remain dependencies.
    cp -a --no-preserve=ownership ${llvm}/. "$core/lib/llvm/"
    chmod -R u+w "$core"
    for owner in ${comgr} ${hipcc} ${rocmCmake} ${hipify}; do
      cp -a --no-preserve=ownership "$owner/." "$core/"
      chmod -R u+w "$core"
    done
    ln -s lib/llvm "$core/llvm"
    for pair in clang:clang clang++:clang++ amdclang:clang amdclang++:clang++ \
        llvm-config:llvm-config llvm-readobj:llvm-readobj; do
      aliasName="''${pair%%:*}"; toolName="''${pair#*:}"
      test ! -e "$core/bin/$aliasName"
      ln -s "../lib/llvm/bin/$toolName" "$core/bin/$aliasName"
      test -x "$core/bin/$aliasName"
    done
    find "$core/lib/llvm" -type f -name oclc_isa_version_803.bc > "$TMPDIR/bitcode"
    test "$(wc -l < "$TMPDIR/bitcode")" -eq 1
    bitcodeDir="$(dirname "$(cat "$TMPDIR/bitcode")")"
    mkdir -p "$core/amdgcn"
    ln -s "$(realpath --relative-to="$core/amdgcn" "$bitcodeDir")" "$core/amdgcn/bitcode"
    test -s "$core/amdgcn/bitcode/oclc_isa_version_803.bc"
    test -f "$core/lib/libamd_comgr.so"
    test -x "$core/bin/hipcc"
    test -x "$core/bin/hipconfig"
    test "$(realpath "$core/bin/clang++")" = "$(realpath "$core/llvm/bin/clang++")"
    ROCM_PATH="$core" HIP_CLANG_PATH="$core/llvm/bin" "$core/bin/hipcc" --version > "$out/share/gfx803/hipcc-version"

    cp ${./native-sdk-sources.json} "$out/share/gfx803/source-lock.json"
    printf '%s\n' 'prospective source-native compiler subset; not imported binary equivalence or runtime acceptance' > "$out/share/gfx803/ADMISSION"
  '';
in
assert builtins.isInt buildJobs && buildJobs > 0;
{ inherit rocmCmake llvm comgr hipcc hipify candidate; }
