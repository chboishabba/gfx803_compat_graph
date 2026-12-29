# First ancillary owners required by the source-native SDK lane.
# Schaka's Docker base supplied these; no historical binary equivalence.
{ pkgs, sourcePlan, librariesHash, compilerRoot, nativeRuntime, nativeBlas ? null, nativeSolver ? null, rocfftSqliteHash ? null, systemOwners ? {}, buildJobs ? 2 }:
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
  mk = { name, blob, marker, parentOwners ? {}, flags ? [], hip ? true, preConfigure ? "", extraInputs ? [], target ? "gfx803" }:
    let
      parents = builtins.attrValues parentOwners;
      view = import ./native-prefix.nix {
        inherit pkgs;
        bootstrapPrefix = sdk;
        components = parentOwners // { runtime = nativeRuntime; };
      };
      prefixes = lib.concatStringsSep ";" (map toString (parents ++ [ view ]));
    in pkgs.runCommand "gfx803-${name}-native-ancillary" {
      nativeBuildInputs = with pkgs; [ cmake ninja git python312 coreutils
        binutils pkg-config stdenv.cc unzip ];
      buildInputs = parents ++ extraInputs;
      dontStrip = true;
      dontPatchELF = true;
    } ''
      set -euo pipefail
      export HOME="$TMPDIR" CMAKE_POLICY_VERSION_MINIMUM=3.5
      export ROCM_PATH="${view}" HIP_PATH="${view}"
      export HIP_CLANG_PATH="${view}/llvm/bin"
      export PATH="${view}/bin:$HIP_CLANG_PATH:$PATH"
      export LD_LIBRARY_PATH="${view}/lib"
      export CC="${view}/llvm/bin/clang"
      export CXX="${if hip then "${view}/bin/hipcc" else "${view}/llvm/bin/clang++"}"
      export HIP_PLATFORM=amd
      export CUDA_VISIBLE_DEVICES="" HIP_VISIBLE_DEVICES="" ROCR_VISIBLE_DEVICES=""
      mkdir -p "$out/share/gfx803"
      test "$(git hash-object "${src}/projects/${name}/CMakeLists.txt")" = "${blob}"
      ${preConfigure}
      cmake -S "${src}/projects/${name}" -B "$TMPDIR/build" -G Ninja \
        -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$out" -DCMAKE_INSTALL_LIBDIR=lib \
        "-DCMAKE_PREFIX_PATH=${prefixes}" -DFETCHCONTENT_FULLY_DISCONNECTED=ON \
        -DGPU_TARGETS=${target} -DAMDGPU_TARGETS=${target} \
        -DBUILD_TEST=OFF -DBUILD_TESTING=OFF -DBUILD_BENCHMARK=OFF \
        ${lib.escapeShellArgs flags} \
        ${lib.optionalString (name == "rocfft") ''"-DFETCHCONTENT_SOURCE_DIR_SQLITE_LOCAL=$TMPDIR/sqlite"''}
      cmake --build "$TMPDIR/build" -j${toString buildJobs} 2>&1 | tee "$out/share/gfx803/build.log"
      cmake --install "$TMPDIR/build"
      test -f "$out/${marker}"
      printf '%s\n' "${pin.rev}" > "$out/share/gfx803/upstream-revision"
      printf '%s\n' "${blob}" > "$out/share/gfx803/cmake-blob"
      printf '%s\n' '${target}' > "$out/share/gfx803/configured-target"
      printf '%s\n' '${if name == "hipblaslt" then "host ABI candidate only; no gfx803 hipBLASLt device execution" else "prospective native ancillary; no GPU qualification"}' > "$out/share/gfx803/ADMISSION"
    '';
  rocrand = mk { name = "rocrand"; blob = "9e8d0526b889584f8bf177d41bce08bae1968e12";
    marker = "lib/librocrand.so"; flags = [ "-DBUILD_SHARED_LIBS=ON" "-DBUILD_FORTRAN_WRAPPER=OFF" ]; };
  rocprim = mk { name = "rocprim"; blob = "1857843ce390e936237c92e8cce9b0b6e0205409";
    marker = "include/rocprim/rocprim.hpp"; flags = [ "-DONLY_INSTALL=ON" "-DBUILD_OFFLOAD_COMPRESS=OFF" ]; };
  hiprand = mk { name = "hiprand"; blob = "1239306ab3375a5a5f521485f9a02780d4576bdb";
    marker = "lib/libhiprand.so"; parentOwners = { inherit rocrand; };
    flags = [ "-DBUILD_SHARED_LIBS=ON" "-DDOWNLOAD_ROCRAND=OFF" "-DROCRAND_FETCH_METHOD=PACKAGE" ]; };
  hipblasCommon = mk { name = "hipblas-common"; blob = "ba54fbace52690ff011736d82458e63b0065ac3e";
    marker = "include/hipblas-common/hipblas-common.h"; hip = false; };
  hipcub = mk { name = "hipcub"; blob = "ccb4b5a11e50233890e8b771bae85e2d3d2b5e6d";
    marker = "include/hipcub/hipcub.hpp"; parentOwners = { inherit rocprim; };
    flags = [ "-DROCPRIM_FETCH_METHOD=PACKAGE" "-DBUILD_OFFLOAD_COMPRESS=OFF" ]; };
  rocthrust = mk { name = "rocthrust"; blob = "c0e579f2457a7a9d5ff18f35ee2137e590dbfcf7";
    marker = "include/thrust/host_vector.h"; parentOwners = { inherit rocprim rocrand; };
    flags = [ "-DROCPRIM_FETCH_METHOD=PACKAGE" "-DROCRAND_FETCH_METHOD=PACKAGE"
      "-DBUILD_OFFLOAD_COMPRESS=OFF" "-DROCTHRUST_USE_LIBHIPCXX=OFF" ]; };
  fftSqlite = assert rocfftSqliteHash != null; pkgs.fetchurl {
    url = "https://www.sqlite.org/2026/sqlite-amalgamation-3510300.zip";
    hash = rocfftSqliteHash;
  };
  rocfft = mk { name = "rocfft"; blob = "4088e21e3893179ec9dde931700b3c3eabdd596d";
    marker = "lib/librocfft.so"; parentOwners = { inherit hiprand rocrand; };
    flags = [ "-DBUILD_SHARED_LIBS=ON" "-DSQLITE_USE_SYSTEM_PACKAGE=OFF"
      "-DUSE_HIPRAND=OFF" "-DROCFFT_MPI_ENABLE=OFF" "-DROCFFT_RCCL_ENABLE=OFF" ];
    preConfigure = ''
      test "$(git hash-object "${src}/projects/rocfft/cmake/sqlite.cmake")" = 6bbf4c34410fea9723791e9b0adadfe327678af3
      python -c 'import hashlib,sys; assert hashlib.file_digest(open(sys.argv[1],"rb"),"sha3_256").hexdigest()=="ced02ff9738970f338c9c8e269897b554bcda73f6cf1029d49459e1324dbeaea"' "${fftSqlite}"
      unzip -q "${fftSqlite}" -d "$TMPDIR"
      mv "$TMPDIR/sqlite-amalgamation-3510300" "$TMPDIR/sqlite"
      test -f "$TMPDIR/sqlite/sqlite3.c"
    '';
  };
  hipfft = mk { name = "hipfft"; blob = "0dcfac513e31994ef9045fc5ed9a13b0416c0dc5";
    marker = "lib/libhipfft.so"; parentOwners = { inherit rocfft hiprand rocrand; };
    flags = [ "-DBUILD_SHARED_LIBS=ON" "-DUSE_HIPRAND=OFF" "-DHIPFFT_MPI_ENABLE=OFF" "-DBUILD_CLIENTS=OFF" ]; };
  rocsparse = assert nativeBlas != null; mk {
    name = "rocsparse"; blob = "7c81992e53113192c8f657141f3212f6ca831373";
    marker = "lib/librocsparse.so"; parentOwners = { rocblas = nativeBlas; inherit rocprim hipblasCommon; };
    flags = [ "-DBUILD_SHARED_LIBS=ON" "-DBUILD_WITH_ROCBLAS=ON" "-DBUILD_WITH_ROCTX=OFF"
      "-DBUILD_COMPRESSED_DBG=OFF" "-DBUILD_WITH_OFFLOAD_COMPRESS=OFF"
      "-DBUILD_CLIENTS_TESTS=OFF" "-DBUILD_CLIENTS_BENCHMARKS=OFF" "-DBUILD_CLIENTS_SAMPLES=OFF" ]; };
  hipsparse = mk { name = "hipsparse"; blob = "b2d3d0892012953611434d4b8947c286c2f0e57e";
    marker = "lib/libhipsparse.so"; parentOwners = { inherit rocsparse rocprim hipblasCommon; rocblas = nativeBlas; };
    flags = [ "-DHIPSPARSE_ENABLE_HIP=ON" "-DHIPSPARSE_ENABLE_CUDA=OFF" "-DHIPSPARSE_ENABLE_CLIENT=OFF" ]; };
  hipblas = assert nativeBlas != null && nativeSolver != null; mk {
    name = "hipblas"; blob = "4ed583e64d6a94000adf9d2caf72343c75bf8f83";
    marker = "lib/libhipblas.so"; parentOwners = { rocblas = nativeBlas; rocsolver = nativeSolver; inherit hipblasCommon rocprim; };
    flags = [ "-DBUILD_SHARED_LIBS=ON" "-DBUILD_WITH_SOLVER=ON" "-DBUILD_CLIENTS_TESTS=OFF" "-DBUILD_CLIENTS_BENCHMARKS=OFF" ]; };
  hipsolver = assert nativeBlas != null && nativeSolver != null; mk {
    name = "hipsolver"; blob = "5a8c4e5e0368959a591d6e13f17398f78cf7d31a";
    marker = "lib/libhipsolver.so"; parentOwners = { rocblas = nativeBlas; rocsolver = nativeSolver; inherit hipblasCommon rocprim; };
    extraInputs = [ pkgs.openblas ];
    flags = [ "-DBUILD_SHARED_LIBS=ON" "-DBUILD_WITH_SPARSE=OFF" "-DBUILD_FORTRAN_BINDINGS=OFF"
      "-DEXPORT_FORTRAN_BINDINGS=OFF" "-DHIPSOLVER_INTERNAL_LAPACK_BUILD=OFF"
      "-DHIPSOLVER_FIND_PACKAGE_LAPACK_CONFIG=OFF" "-DBUILD_CLIENTS_TESTS=OFF"
      "-DBUILD_CLIENTS_BENCHMARKS=OFF" "-DBUILD_CLIENTS_SAMPLES=OFF" ];
  };
  # The reviewed Torch build requires the hipBLASLt ABI even though the
  # original gfx803 configuration does not admit its device kernels.
  # Build the genuine host implementation, not fabricated API stubs.
  # gfx942 is a supported metadata target for the host-only build.
  hipblaslt = assert systemOwners != {} && nativeBlas != null && nativeSolver != null; mk {
    name = "hipblaslt"; blob = "0e77bbf27c3c9cc8fd903eaacb114389c2fe1e86";
    marker = "lib/libhipblaslt.so"; target = "gfx942";
    parentOwners = { inherit hipblasCommon hipblas; rocblas = nativeBlas; rocsolver = nativeSolver; } // systemOwners;
    extraInputs = with pkgs; [ msgpack boost ];
    flags = [ "-DHIPBLASLT_ENABLE_HOST=ON" "-DTENSILELITE_ENABLE_HOST=ON"
      "-DHIPBLASLT_ENABLE_DEVICE=OFF" "-DHIPBLASLT_ENABLE_EXTOPS=OFF"
      "-DHIPBLASLT_ENABLE_MATRIX_TRANSFORM=OFF" "-DHIPBLASLT_ENABLE_CLIENT=OFF"
      "-DHIPBLASLT_ENABLE_FETCH=OFF" "-DHIPBLASLT_BUNDLE_PYTHON_DEPS=OFF"
      "-DHIPBLASLT_ENABLE_ROCROLLER=OFF" "-DHIPBLASLT_ENABLE_MARKER=OFF"
      "-DHIPBLASLT_ENABLE_OPENMP=OFF" "-DTENSILELITE_BUILD_TESTING=OFF"
      "-DTENSILELITE_ENABLE_CLIENT=OFF" ];
  };
in
assert pin.repo == "ROCm/rocm-libraries";
assert pin.rev == "39d8d60365d2272a5366f76ccb3bfba24b219eaf";
{ inherit rocrand rocprim hiprand hipblasCommon hipcub rocthrust rocfft hipfft rocsparse hipsparse hipblas hipsolver hipblaslt; }
