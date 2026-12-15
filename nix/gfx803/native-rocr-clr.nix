# Source-native ROCr/CLR bootstrap, using Schaka's exact ordered recipe.
# Separate patched-source and compiled-candidate outputs. No GPU or activation.
{ pkgs ? import <nixpkgs> {}, sourcePlan, schakaHash, systemsHash, rocmStore, nativeCompilerRoot ? null,
  bootstrapOwners ? {}, buildJobs ? 2 }:
let
  plan = builtins.fromJSON (builtins.readFile sourcePlan);
  schakaRev = "8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78";
  systemsRev = plan.sources.ROCM_SYSTEMS_REF.rev;
  valid = plan.source_repo == "Schaka/rocm-gfx803"
    && plan.source_revision == schakaRev
    && plan.sources.ROCM_SYSTEMS_REF.repo == "ROCm/rocm-systems"
    && builtins.match "[0-9a-f]{40}" systemsRev != null
    && (nativeCompilerRoot != null || builtins.match "/nix/store/[0-9a-z]{32}-[A-Za-z0-9+._?=-]+" rocmStore != null)
    && builtins.isInt buildJobs && buildJobs > 0;
  schaka = pkgs.fetchgit {
    url = "https://github.com/Schaka/rocm-gfx803.git";
    rev = schakaRev;
    hash = schakaHash;
    fetchSubmodules = false;
    leaveDotGit = false;
  };
  systems = pkgs.fetchgit {
    url = "https://github.com/ROCm/rocm-systems.git";
    rev = systemsRev;
    hash = systemsHash;
    fetchSubmodules = false;
    leaveDotGit = false;
  };
  sdk = if nativeCompilerRoot == null then builtins.storePath rocmStore else nativeCompilerRoot;
  compilerView = if nativeCompilerRoot == null || bootstrapOwners == {} then "${sdk}/core-10.1" else
    import ./native-prefix.nix { inherit pkgs; bootstrapPrefix = "${sdk}/core-10.1"; components = bootstrapOwners; };
  python = pkgs.python312.withPackages (ps: [ ps.cppheaderparser ]);
  helper = ../../scripts/gfx803_native_rocr_recipe.py;
  common = with pkgs; [ bash coreutils findutils git gnugrep gnused gawk
    binutils python312 ];
  patchedSource = pkgs.runCommand "gfx803-schaka-rocr-clr-patched-source" {
    nativeBuildInputs = common;
  } ''
    set -euo pipefail
    export HOME="$TMPDIR"
    mkdir -p "$out/share/gfx803"
    cp -R --no-preserve=mode,ownership ${systems} "$TMPDIR/systems"
    chmod -R u+w "$TMPDIR/systems"
    git -C "$TMPDIR/systems" init -q
    for p in rocr-runtime clr hip; do
      test -d "$TMPDIR/systems/projects/$p"
    done
    ${pkgs.python312}/bin/python ${helper} stage --donor ${schaka} --out "$out/share/gfx803"
    export GFX803_SYSTEMS_SOURCE="$TMPDIR/systems" GFX803_DONOR="${schaka}"
    sh "$out/share/gfx803/patch.sh" 2>&1 | tee "$out/share/gfx803/patch.log"
    rm -rf "$TMPDIR/systems/.git"
    mv "$TMPDIR/systems" "$out/source"
    printf '%s\n' '${systemsRev}' > "$out/share/gfx803/rocm-systems-revision"
  '';
  candidate = pkgs.runCommand "gfx803-schaka-rocr-clr-native-candidate" {
    nativeBuildInputs = common ++ [ pkgs.cmake pkgs.gnumake pkgs.pkg-config
      pkgs.ninja pkgs.stdenv.cc pkgs.xxd python ];
    buildInputs = with pkgs; [ numactl libdrm elfutils libGL xorg.libX11
      libglvnd xorg.libXext xorg.libXrandr xorg.libXi zlib ] ++ builtins.attrValues bootstrapOwners;
    dontStrip = true;
    dontPatchELF = true;
  } ''
    set -euo pipefail
    export HOME="$TMPDIR"
    mkdir -p "$out/share/gfx803"
    cp -R --no-preserve=mode,ownership ${patchedSource}/source "$TMPDIR/systems"
    chmod -R u+w "$TMPDIR/systems"
    cp ${patchedSource}/share/gfx803/{build.sh,source-owners.json,patch.log,rocm-systems-revision} "$out/share/gfx803/"
    export GFX803_SYSTEMS_SOURCE="$TMPDIR/systems" GFX803_DONOR="${schaka}"
    export GFX803_NATIVE_PREFIX="$out"
    export GFX803_BOOTSTRAP_PREFIX="${compilerView}"
    export BUILD_PARALLEL_LEVEL=${toString buildJobs}
    export ROCM_PATH="$GFX803_BOOTSTRAP_PREFIX" HIP_PATH="$GFX803_BOOTSTRAP_PREFIX"
    test -x "$ROCM_PATH/bin/hipcc"
    test -x "$ROCM_PATH/llvm/bin/clang++"
    export HIP_CLANG_PATH="$ROCM_PATH/llvm/bin"
    unset LD_PRELOAD LD_AUDIT LD_LIBRARY_PATH PYTHONPATH
    # Schaka invokes make directly after cmake, so do not allow a Nix
    # environment generator default to select Ninja.
    export CMAKE_GENERATOR="Unix Makefiles"
    export CMAKE_PREFIX_PATH="$GFX803_BOOTSTRAP_PREFIX"
    export PATH="${python}/bin:$ROCM_PATH/bin:$HIP_CLANG_PATH:$PATH"
    (
      export LD_LIBRARY_PATH="$out/lib:${sdk}/lib:$ROCM_PATH/lib"
      sh "$out/share/gfx803/build.sh"
    ) 2>&1 | tee "$out/share/gfx803/build.log"
    for n in libhsa-runtime64 libamdhip64 libhiprtc libhiprtc-builtins; do
      file="$(readlink -e "$out/lib/$n.so")"
      case "$file" in "$out"/lib/*) ;; *) exit 1 ;; esac
      readelf -h "$file" > "$out/share/gfx803/$n.elf.txt"
      LD_LIBRARY_PATH="$out/lib:${sdk}/lib:$ROCM_PATH/lib" \
        ${pkgs.glibc.bin}/bin/ldd "$file" > "$out/share/gfx803/$n.ldd.txt"
    done
    ${pkgs.python312}/bin/python ${helper} audit --out "$out" --sdk "${sdk}" ${pkgs.lib.optionalString (nativeCompilerRoot != null) "--native-compiler"}
  '';
in
assert valid;
{ inherit patchedSource candidate; }
