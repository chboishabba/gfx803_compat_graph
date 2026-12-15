# Prospective offline CGet dependency producers. Retain separate prefixes
# for conflicting JSON/Eigen versions; CMake uses the selected owners in order.
# No rbuild or cget online bootstrap. Not a historical installation replay.
{ pkgs, sourceHashes, compilerPrefix, buildPython, migraphxEigenHash ? null,
  buildJobs ? 2 }:
let
  lib = pkgs.lib;
  lock = builtins.fromJSON (builtins.readFile ./native-cget-sources.json);
  base = import ./native-cget-base.nix {
    inherit pkgs compilerPrefix buildJobs;
    recipeHash = sourceHashes.recipes;
  };
  fetch = key: let pin = lock.git_sources.${key}; in pkgs.fetchgit {
    url = "https://github.com/${pin.repo}.git";
    rev = pin.rev;
    hash = sourceHashes.${key};
    fetchSubmodules = pin.fetchSubmodules;
    leaveDotGit = false;
  };
  mk = { key, src ? fetch key, subdir ? ".", flags ? [], parents ? [],
         marker, archive ? false, zip ? false }:
    let
      prefixes = lib.concatStringsSep ";" (map toString parents);
      cmdFlags = lib.escapeShellArgs flags;
    in pkgs.runCommand "gfx803-cget-${key}-native-candidate" {
      nativeBuildInputs = (with pkgs; [ cmake ninja coreutils gnutar gzip unzip
        pkg-config stdenv.cc git ]) ++ [ buildPython ];
      # Boost is a system dependency of the original msgpack recipe;
      # its exact Nixpkgs lock is independent of the CGet requirements.
      buildInputs = parents ++ lib.optionals (key == "msgpack") [ pkgs.boost ];
      dontStrip = true;
    } ''
      set -euo pipefail
      export HOME="$TMPDIR" CMAKE_POLICY_VERSION_MINIMUM=3.5
      export PYTHONNOUSERSITE=1 PIP_NO_INDEX=1
      export CC="${compilerPrefix}/llvm/bin/clang"
      export CXX="${compilerPrefix}/llvm/bin/clang++"
      test -x "$CC"; test -x "$CXX"
      mkdir -p "$TMPDIR/src" "$out/share/gfx803"
      ${if zip then ''
        unzip -q "${src}" -d "$TMPDIR/unpacked"
        roots=("$TMPDIR/unpacked/"*)
        test "''${#roots[@]}" -eq 1
        cp -R "''${roots[0]}/." "$TMPDIR/src/"
      '' else if archive then ''
        tar -xzf "${src}" --strip-components=1 -C "$TMPDIR/src"
      '' else ''
        cp -R --no-preserve=mode,ownership "${src}/." "$TMPDIR/src/"
      ''}
      chmod -R u+w "$TMPDIR/src"
      cmake -S "$TMPDIR/src/${subdir}" -B "$TMPDIR/build" -G Ninja \
        -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$out" \
        -DCMAKE_INSTALL_LIBDIR=lib -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
        -DBUILD_TESTING=OFF -DFETCHCONTENT_FULLY_DISCONNECTED=ON \
        "-DCMAKE_PREFIX_PATH=${prefixes}" \
        -DCMAKE_FIND_USE_PACKAGE_REGISTRY=OFF -DCMAKE_FIND_USE_SYSTEM_PACKAGE_REGISTRY=OFF \
        "-DPython3_EXECUTABLE=${buildPython}/bin/python3" ${cmdFlags}
      cmake --build "$TMPDIR/build" -j${toString buildJobs} 2>&1 | tee "$out/share/gfx803/build.log"
      cmake --install "$TMPDIR/build"
      test -e "$out/${marker}"
      printf '%s\n' "${src}" > "$out/share/gfx803/source-owner"
    '';
  bzip2 = base.bzip2;
  sqlite = base.sqlite;
  zstd = mk { key = "zstd"; subdir = "build/cmake"; marker = "include/zstd.h"; };
  miopenJson = mk { key = "miopenJson"; marker = "include/nlohmann/json.hpp";
    flags = [ "-DJSON_MultipleHeaders=ON" "-DJSON_BuildTests=OFF" ]; };
  functionalPlus = mk { key = "functionalPlus"; marker = "include/fplus/fplus.hpp"; };
  miopenEigen = mk { key = "miopenEigen"; marker = "include/eigen3/Eigen/Core";
    flags = [ "-DEIGEN_BUILD_DOC=OFF" ]; };
  frugallyDeep = mk { key = "frugallyDeep"; marker = "include/fdeep/fdeep.hpp";
    parents = [ functionalPlus miopenEigen miopenJson ];
    flags = [ "-DFDEEP_BUILD_UNITTEST=OFF" ]; };
  googletest = mk { key = "googletest"; marker = "include/gtest/gtest.h";
    flags = [ "-DINSTALL_GTEST=ON" ]; };
  abseil = mk { key = "abseil"; marker = "include/absl/base/config.h";
    flags = [ "-DABSL_ENABLE_INSTALL=ON" "-DABSL_MSVC_STATIC_RUNTIME=Off" ]; };
  zlib = mk { key = "zlib"; marker = "include/zlib.h"; zip = true;
    src = pkgs.fetchurl {
      url = "https://github.com/madler/zlib/archive/refs/tags/v1.2.12.zip";
      sha256 = "7c9917b80c125e317e44c9d83a4c15390dac9967df27397024beaf4342e0f8cd";
    }; };
  protobuf = mk { key = "protobuf"; marker = "bin/protoc"; parents = [ abseil zlib ];
    flags = [ "-Dprotobuf_BUILD_TESTS=OFF" "-Dprotobuf_BUILD_SHARED_LIBS=OFF"
      "-Dprotobuf_MSVC_STATIC_RUNTIME=OFF" "-Dprotobuf_BUILD_LIBPROTOC=ON"
      "-Dprotobuf_BUILD_PROTOC_BINARIES=ON" "-Dprotobuf_BUILD_PROTOBUF_BINARIES=ON"
      "-Dprotobuf_LOCAL_DEPENDENCIES_ONLY=ON" ]; };
  migraphxJson = mk { key = "migraphxJson"; marker = "include/nlohmann/json.hpp";
    flags = [ "-DJSON_BuildTests=OFF" ]; };
  pybind11 = mk { key = "pybind11"; marker = "include/pybind11/pybind11.h";
    flags = [ "-DPYBIND11_TEST=OFF" "-DPYBIND11_INSTALL=ON" ]; };
  msgpack = mk { key = "msgpack"; marker = "include/msgpack.hpp";
    parents = [ zlib ]; flags = [ "-DMSGPACK_BUILD_TESTS=OFF" "-DMSGPACK_BUILD_EXAMPLES=OFF" ]; };
  migraphxRocmCmake = mk { key = "migraphxRocmCmake"; marker = "share";
    flags = [ "-DBUILD_TESTING=OFF" ]; };
  migraphxEigen = assert migraphxEigenHash != null; mk {
    key = "migraphxEigen"; marker = "include/eigen3/Eigen/Core"; archive = true;
    src = pkgs.fetchurl { url = lock.archives.migraphxEigen.url; hash = migraphxEigenHash; };
    flags = [ "-DEIGEN_BUILD_DOC=OFF" "-DEIGEN_BUILD_LAPACK=OFF" ];
  };
in
assert builtins.isInt buildJobs && buildJobs > 0;
{
  miopen = { inherit bzip2 sqlite zstd miopenJson functionalPlus miopenEigen frugallyDeep googletest; };
  migraphx = { inherit abseil protobuf migraphxJson pybind11 msgpack sqlite migraphxRocmCmake migraphxEigen zlib; };
}
