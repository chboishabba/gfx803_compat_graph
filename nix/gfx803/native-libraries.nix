# Original Schaka library recipes in separate native Nix outputs.
# Compiler SDK is a bootstrap dependency; no implicit Nixpkgs ROCm.
# Fixed-output fetch hashes must be supplied from actual source acquisition.
{ pkgs ? import <nixpkgs> {}, sourcePlan, schakaHash, librariesHash, migraphxHash,
  rocmStore, nativeCompilerRoot ? null, nativeRuntime, miopenDeps ? null, miopenDependencyOwners ? null, ancillaryOwners ? {}, extraBuildInputs ? [], buildJobs ? 2 }:
let
  lib = pkgs.lib;
  plan = builtins.fromJSON (builtins.readFile sourcePlan);
  revision = "8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78";
  librariesRev = plan.sources.ROCM_LIBRARIES_REF.rev;
  migraphxRev = plan.sources.MIGRAPHX_REF.rev;
  valid = plan.source_repo == "Schaka/rocm-gfx803"
    && plan.source_revision == revision
    && plan.sources.ROCM_LIBRARIES_REF.repo == "ROCm/rocm-libraries"
    && plan.sources.MIGRAPHX_REF.repo == "ROCm/AMDMIGraphX"
    && builtins.match "[0-9a-f]{40}" librariesRev != null
    && builtins.match "[0-9a-f]{40}" migraphxRev != null
    && (nativeCompilerRoot != null || builtins.match "/nix/store/[0-9a-z]{32}-[A-Za-z0-9+._?=-]+" rocmStore != null)
    && builtins.isInt buildJobs && buildJobs > 0;
  schaka = pkgs.fetchgit {
    url = "https://github.com/Schaka/rocm-gfx803.git";
    rev = revision;
    hash = schakaHash;
    fetchSubmodules = false;
    leaveDotGit = false;
  };
  libraries = pkgs.fetchgit {
    url = "https://github.com/ROCm/rocm-libraries.git";
    rev = librariesRev;
    hash = librariesHash;
    fetchSubmodules = false;
    leaveDotGit = false;
  };
  migraphx = pkgs.fetchgit {
    url = "https://github.com/ROCm/AMDMIGraphX.git";
    rev = migraphxRev;
    hash = migraphxHash;
    fetchSubmodules = false;
    leaveDotGit = false;
  };
  sdk = if nativeCompilerRoot == null then builtins.storePath rocmStore else nativeCompilerRoot;
  helper = ../../scripts/gfx803_native_library_recipe.py;
  python = pkgs.python312.withPackages (ps: [ ps.pyyaml ps.joblib ]);
  common = with pkgs; [ bash coreutils findutils gnugrep gnused gawk patch git binutils ];
  runtimeOwners = {
    libhsa-runtime64 = nativeRuntime;
    libamdhip64 = nativeRuntime;
    libhiprtc = nativeRuntime;
    libhsakmt = nativeRuntime;
    libamd_comgr = sdk;
  };
  patchComponent = component:
    let isMig = component == "migraphx";
        source = if isMig then migraphx else libraries;
        sourceRev = if isMig then migraphxRev else librariesRev;
    in pkgs.runCommand "gfx803-${component}-patched-source" {
      nativeBuildInputs = common ++ [ pkgs.python312 ];
    } ''
      set -euo pipefail
      export HOME="$TMPDIR" ROCM_ARCH=gfx803
      # REF is required by the original MIGraphX patch stage.
      export MIGRAPHX_REF="${sourceRev}"
      mkdir -p "$out/share/gfx803"
      cp -R --no-preserve=mode,ownership ${source} "$TMPDIR/source"
      chmod -R u+w "$TMPDIR/source"
      export GFX803_SOURCE_ROOT="$TMPDIR/source" GFX803_DONOR="${schaka}"
      python ${helper} stage --component ${component} --donor ${schaka} --out "$out/share/gfx803"
      sh "$out/share/gfx803/patch.sh" 2>&1 | tee "$out/share/gfx803/patch.log"
      mv "$TMPDIR/source" "$out/source"
      printf '%s\n' '${sourceRev}' > "$out/share/gfx803/upstream-revision"
    '';
  patched = lib.genAttrs [ "rocblas" "miopen" "rocsolver" "migraphx" ] patchComponent;

  buildComponent = component: parents: depOwners: deps:
    let
      family = { rocblas = "librocblas"; miopen = "libMIOpen"; rocsolver = "librocsolver"; }.${component};
      nativePrefixes = [ nativeRuntime ] ++ parents;
      neededAncillary = if component == "miopen" then builtins.intersectAttrs { rocrand = null; } ancillaryOwners
        else builtins.intersectAttrs { rocprim = null; hipblasCommon = null; } ancillaryOwners;
      view = if nativeCompilerRoot == null then "${sdk}/core-10.1" else import ./native-prefix.nix {
        inherit pkgs;
        bootstrapPrefix = "${sdk}/core-10.1";
        components = neededAncillary // { runtime = nativeRuntime; }
          // lib.optionalAttrs (component == "rocsolver") { inherit rocblas; };
      };
      prefixes = deps ++ nativePrefixes ++ [ view ];
      cmakePrefixes = lib.concatStringsSep ";" (map toString prefixes);
      envPrefixes = lib.concatStringsSep ":" (map toString prefixes);
      ldPaths = lib.concatStringsSep ":" (map (p: "${p}/lib") (nativePrefixes ++ deps));
      cgetOwned = component == "miopen" && miopenDependencyOwners != null;
      cgetInventory = builtins.fromJSON (builtins.readFile ./miopen-dependency-inputs.json);
      cgetOwnerMap = if cgetOwned then pkgs.writeText "gfx803-miopen-cget-owners.json"
        (builtins.toJSON miopenDependencyOwners) else null;
      selected = pkgs.writeText "gfx803-${component}-dependency-owners.json"
        (builtins.toJSON (runtimeOwners // depOwners));
    in pkgs.runCommand "gfx803-${component}-native-candidate" {
      nativeBuildInputs = common ++ [ python pkgs.cmake pkgs.ninja pkgs.gnumake
        pkgs.pkg-config pkgs.stdenv.cc pkgs.gfortran pkgs.ccache ];
      buildInputs = (with pkgs; [ fmt boost zlib ]) ++ deps ++ extraBuildInputs
        ++ lib.optionals (!cgetOwned) (with pkgs; [ msgpack sqlite bzip2 ]);
      dontStrip = true;
      dontPatchELF = true;
    } ''
      set -euo pipefail
      export HOME="$TMPDIR"
      mkdir -p "$out/share/gfx803" "$out/lib" "$out/include" "$out/share"
      cp -R --no-preserve=mode,ownership ${patched.${component}}/source "$TMPDIR/source"
      chmod -R u+w "$TMPDIR/source"
      cp ${patched.${component}}/share/gfx803/{build.sh,source-owners.json,patch.log,upstream-revision} "$out/share/gfx803/"
      cp ${selected} "$out/share/gfx803/dependency-owners.json"
      ${lib.optionalString cgetOwned ''
        test "${librariesRev}" = "${cgetInventory.revision}"
        test "$(git hash-object "$TMPDIR/source/projects/miopen/requirements.txt")" = "${cgetInventory.git_blob}"
        ${pkgs.python312}/bin/python ${../../scripts/gfx803_cget_closure.py} \
          --component miopen --requirements "$TMPDIR/source/projects/miopen/requirements.txt" \
          --inventory ${./miopen-dependency-inputs.json} --owners "${cgetOwnerMap}" \
          --out "$out/share/gfx803/cget-inputs.json"
      ''}
      export GFX803_SOURCE_ROOT="$TMPDIR/source" GFX803_DONOR="${schaka}"
      export GFX803_NATIVE_PREFIX="$out" GFX803_SDK_PREFIX="${view}"
      export ROCM_PATH="$GFX803_SDK_PREFIX" HIP_PATH="${if nativeCompilerRoot == null then nativeRuntime else view}"
      export ROCM_ARCH=gfx803 BUILD_PARALLEL_LEVEL=${toString buildJobs}
      export CMAKE_POLICY_VERSION_MINIMUM=3.5
      export CMAKE_GENERATOR="Unix Makefiles"
      export CMAKE_PREFIX_PATH="${envPrefixes}" GFX803_CMAKE_PREFIXES="${cmakePrefixes}"
      test -x "$GFX803_SDK_PREFIX/bin/hipcc"
      test -x "$GFX803_SDK_PREFIX/llvm/bin/clang++"
      export HIP_CLANG_PATH="$GFX803_SDK_PREFIX/llvm/bin"
      unset LD_PRELOAD LD_AUDIT LD_LIBRARY_PATH PYTHONPATH
      export PATH="${python}/bin:${nativeRuntime}/bin:$GFX803_SDK_PREFIX/bin:$HIP_CLANG_PATH:$PATH"
      (
        export LD_LIBRARY_PATH="$out/lib:${ldPaths}:${sdk}/lib:$GFX803_SDK_PREFIX/lib"
        sh "$out/share/gfx803/build.sh"
      ) 2>&1 | tee "$out/share/gfx803/build.log"
      ${lib.optionalString cgetOwned ''
        ${pkgs.python312}/bin/python ${../../scripts/gfx803_cget_closure.py} \
          --component miopen --requirements "$TMPDIR/source/projects/miopen/requirements.txt" \
          --inventory ${./miopen-dependency-inputs.json} --owners "${cgetOwnerMap}" \
          --cache "$TMPDIR/source/projects/miopen/build/CMakeCache.txt" \
          --out "$out/share/gfx803/cget-configured-inputs.json"
      ''}
      file="$(readlink -e "$out/lib/${family}.so")"
      case "$file" in "$out"/lib/*) ;; *) exit 1 ;; esac
      readelf -d "$file" > "$out/share/gfx803/dynamic.txt"
      if [ "${component}" != miopen ]; then
        objcopy -O binary --only-section=.hip_fatbin "$file" "$out/share/gfx803/fatbin.bin"
      fi
      LD_LIBRARY_PATH="$out/lib:${ldPaths}:${sdk}/lib:$GFX803_SDK_PREFIX/lib" \
        ${pkgs.glibc.bin}/bin/ldd "$file" > "$out/share/gfx803/ldd.txt"
      ${pkgs.python312}/bin/python ${helper} audit --component ${component} \
        --out "$out" --dependencies "$out/share/gfx803/dependency-owners.json" ${lib.optionalString (nativeCompilerRoot != null) "--native-compiler"}
    '';
  blasAncillary = lib.optionals (ancillaryOwners != {}) [ ancillaryOwners.rocprim ancillaryOwners.hipblasCommon ];
  randAncillary = lib.optionals (ancillaryOwners != {}) [ ancillaryOwners.rocrand ];
  randOwners = lib.optionalAttrs (ancillaryOwners != {}) { librocrand = ancillaryOwners.rocrand; };
  rocblas = buildComponent "rocblas" blasAncillary {} [];
  miopen = assert miopenDeps != null || miopenDependencyOwners != null;
    buildComponent "miopen" randAncillary randOwners (if miopenDependencyOwners == null then [ miopenDeps ]
    else builtins.attrValues miopenDependencyOwners);
  rocsolver = buildComponent "rocsolver" ([ rocblas ] ++ blasAncillary) { librocblas = rocblas; } [];
in
assert valid;
{
  inherit patched rocblas miopen rocsolver;
  # MIGraphX's original rbuild/cget dependency acquisition still needs
  # fixed-output source locks and offline assembly before its compiled output.
  migraphxPatchedSource = patched.migraphx;
}
