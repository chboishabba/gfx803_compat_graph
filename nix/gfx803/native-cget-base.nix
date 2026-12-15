# Original cget recipe-owned archive builds, shared by the prospective
# MIOpen and MIGraphX dependency graphs. Not a complete cget closure.
{ pkgs, recipeHash, compilerPrefix, buildJobs ? 2 }:
let
  lock = builtins.fromJSON (builtins.readFile ./native-cget-sources.json);
  pin = lock.git_sources.recipes;
  recipes = pkgs.fetchgit {
    url = "https://github.com/${pin.repo}.git";
    rev = pin.rev;
    hash = recipeHash;
    fetchSubmodules = false;
    leaveDotGit = false;
  };
  mk = name:
    let a = lock.archives.${name};
        src = pkgs.fetchurl { inherit (a) url sha256; };
        recipe = "${recipes}/${a.recipe}";
    in pkgs.runCommand "gfx803-cget-${name}-native-candidate" {
      nativeBuildInputs = with pkgs; [ cmake ninja git gnutar gzip coreutils stdenv.cc ];
      dontStrip = true;
    } ''
      set -euo pipefail
      export HOME="$TMPDIR"
      test "$(git hash-object "${recipe}")" = "${a.recipe_blob}"
      test "$(git hash-object "$(dirname "${recipe}")/package.txt")" = "${a.package_blob}"
      mkdir -p "$TMPDIR/src" "$out/share/gfx803"
      tar -xzf "${src}" --strip-components=1 -C "$TMPDIR/src"
      cp "${recipe}" "$TMPDIR/src/CMakeLists.txt"
      chmod u+w "$TMPDIR/src/CMakeLists.txt"
      export CC="${compilerPrefix}/llvm/bin/clang"
      export CXX="${compilerPrefix}/llvm/bin/clang++"
      test -x "$CC"; test -x "$CXX"
      export CMAKE_POLICY_VERSION_MINIMUM=3.5
      cmake -S "$TMPDIR/src" -B "$TMPDIR/build" -G Ninja \
        -DCMAKE_INSTALL_PREFIX="$out" -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_INSTALL_RPATH="$out/lib" -DCMAKE_PREFIX_PATH="${recipes}/cmake" \
        -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DBUILD_TESTING=OFF
      cmake --build "$TMPDIR/build" -j${toString buildJobs} 2>&1 | tee "$out/share/gfx803/build.log"
      cmake --install "$TMPDIR/build"
      test -f "$out/include/${if name == "bzip2" then "bzlib.h" else "sqlite3.h"}"
      test -x "$out/bin/${if name == "bzip2" then "bzip2" else "sqlite3"}"
      cp "${recipe}" "$out/share/gfx803/original-build.cmake"
      printf '%s\n' "${a.sha256}" > "$out/share/gfx803/archive-sha256"
    '';
in
assert builtins.isInt buildJobs && buildJobs > 0;
{ inherit recipes; bzip2 = mk "bzip2"; sqlite = mk "sqlite"; }
