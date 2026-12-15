# First ancillary owners required by the source-native SDK lane.
# Schaka's Docker base supplied these; no historical binary equivalence.
{ pkgs, sourcePlan, librariesHash, compilerRoot, nativeRuntime, buildJobs ? 2 }:
let
  lib = pkgs.lib;
  plan = builtins.fromJSON (builtins.readFile sourcePlan);
  pin = plan.sources.ROCM_LIBRARIES_REF;
  src = pkgs.fetchgit {
    url = "https://github.com/ROCm/rocm-libraries.git";
    rev = pin.rev;
    hash = librariesHash;
    fetchSubmodules = false;
    leaveDotGit = false;
  };
  sdk = "${compilerRoot}/core-10.1";
  mk = { name, blob, marker, parents ? [], flags ? [], hip ? true }:
    let prefixes = lib.concatStringsSep ";" (map toString (parents ++ [ nativeRuntime sdk ]));
    in pkgs.runCommand "gfx803-${name}-native-ancillary" {
      nativeBuildInputs = with pkgs; [ cmake ninja git python312 coreutils
        binutils pkg-config stdenv.cc ];
      buildInputs = parents;
      dontStrip = true;
      dontPatchELF = true;
    } ''
      set -euo pipefail
      export HOME="$TMPDIR" CMAKE_POLICY_VERSION_MINIMUM=3.5
      export ROCM_PATH="${sdk}" HIP_PATH="${nativeRuntime}"
      export HIP_CLANG_PATH="${sdk}/llvm/bin"
      export PATH="${nativeRuntime}/bin:${sdk}/bin:$HIP_CLANG_PATH:$PATH"
      export LD_LIBRARY_PATH="${nativeRuntime}/lib:${sdk}/lib"
      export CC="${sdk}/llvm/bin/clang"
      export CXX="${if hip then "${sdk}/bin/hipcc" else "${sdk}/llvm/bin/clang++"}"
      export HIP_PLATFORM=amd
      export CUDA_VISIBLE_DEVICES="" HIP_VISIBLE_DEVICES="" ROCR_VISIBLE_DEVICES=""
      mkdir -p "$out/share/gfx803"
      test "$(git hash-object "${src}/projects/${name}/CMakeLists.txt")" = "${blob}"
      cmake -S "${src}/projects/${name}" -B "$TMPDIR/build" -G Ninja \
        -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$out" -DCMAKE_INSTALL_LIBDIR=lib \
        "-DCMAKE_PREFIX_PATH=${prefixes}" -DFETCHCONTENT_FULLY_DISCONNECTED=ON \
        -DGPU_TARGETS=gfx803 -DAMDGPU_TARGETS=gfx803 \
        -DBUILD_TEST=OFF -DBUILD_TESTING=OFF -DBUILD_BENCHMARK=OFF \
        ${lib.escapeShellArgs flags}
      cmake --build "$TMPDIR/build" -j${toString buildJobs} 2>&1 | tee "$out/share/gfx803/build.log"
      cmake --install "$TMPDIR/build"
      test -f "$out/${marker}"
      printf '%s\n' "${pin.rev}" > "$out/share/gfx803/upstream-revision"
      printf '%s\n' "${blob}" > "$out/share/gfx803/cmake-blob"
      printf '%s\n' 'prospective native ancillary; no GPU qualification' > "$out/share/gfx803/ADMISSION"
    '';
  rocrand = mk { name = "rocrand"; blob = "9e8d0526b889584f8bf177d41bce08bae1968e12";
    marker = "lib/librocrand.so"; flags = [ "-DBUILD_SHARED_LIBS=ON" "-DBUILD_FORTRAN_WRAPPER=OFF" ]; };
  rocprim = mk { name = "rocprim"; blob = "1857843ce390e936237c92e8cce9b0b6e0205409";
    marker = "include/rocprim/rocprim.hpp"; flags = [ "-DONLY_INSTALL=ON" "-DBUILD_OFFLOAD_COMPRESS=OFF" ]; };
  hiprand = mk { name = "hiprand"; blob = "1239306ab3375a5a5f521485f9a02780d4576bdb";
    marker = "lib/libhiprand.so"; parents = [ rocrand ];
    flags = [ "-DBUILD_SHARED_LIBS=ON" "-DDOWNLOAD_ROCRAND=OFF" "-DROCRAND_FETCH_METHOD=PACKAGE" ]; };
  hipblasCommon = mk { name = "hipblas-common"; blob = "ba54fbace52690ff011736d82458e63b0065ac3e";
    marker = "include/hipblas-common/hipblas-common.h"; hip = false; };
in
assert pin.repo == "ROCm/rocm-libraries";
assert pin.rev == "39d8d60365d2272a5366f76ccb3bfba24b219eaf";
{ inherit rocrand rocprim hiprand hipblasCommon; }
