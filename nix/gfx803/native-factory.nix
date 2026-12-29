# Source-native candidate build DAG. Not an accepted runtime or a release.
# Invoke with a retained source plan, fixed-output source hashes, an imported
# compiler SDK and explicit offline dependency inputs. No Docker build or GPU.
{ pkgs ? import <nixpkgs> {}, sourcePlan, sourceHashes, rocmStore ? null, miopenDeps ? null,
  tritonLLVM, tritonBuildPython, extraLibraryBuildInputs ? [], buildJobs ? 2,
  migraphxInputs ? null, frameworkInputs ? null, finalPython ? null,
  sdkSourceHashes ? null, useNativeSdk ? false, cgetSourceHashes ? null, cgetBuildPython ? null, migraphxEigenHash ? null, rocfftSqliteHash ? null, runtimePythonLock ? null,
  runtimePythonWheelhouse ? null, runtimePythonArchiveLock ? null,
  tritonBuildPythonLock ? null, tritonBuildPythonWheelhouse ? null, tritonBuildPythonArchiveLock ? null }:
let
  plan = builtins.fromJSON (builtins.readFile sourcePlan);
  rev = "8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78";
  common = { inherit pkgs sourcePlan buildJobs; schakaHash = sourceHashes.schaka; };
  schaka = pkgs.fetchgit {
    url = "https://github.com/Schaka/rocm-gfx803.git";
    rev = rev;
    hash = sourceHashes.schaka;
    fetchSubmodules = false;
    leaveDotGit = false;
  };
  runtime = import ./native-rocr-clr.nix (common // {
    inherit rocmStore nativeCompilerRoot;
    systemsHash = sourceHashes.systems;
    bootstrapOwners = builtins.intersectAttrs { rocmCore = null; rocprofilerRegister = null; } systemsAncillary;
  });
  libraries = import ./native-libraries.nix (common // {
    inherit rocmStore nativeCompilerRoot;
    ancillaryOwners = builtins.intersectAttrs { rocrand = null; rocprim = null; hiprand = null; hipblasCommon = null; } ancillary;
    miopenDeps = if cgetDeps == null then miopenDeps else null;
    miopenDependencyOwners = if cgetDeps == null then null else cgetDeps.miopen;
    nativeRuntime = runtime.candidate;
    librariesHash = sourceHashes.libraries;
    migraphxHash = sourceHashes.migraphx;
    extraBuildInputs = extraLibraryBuildInputs;
  });
  shim = import ./native-sgemm-shim.nix {
    inherit pkgs rocmStore nativeCompilerRoot;
    schakaSource = schaka;
    nativeRuntime = runtime.candidate;
    nativeBlas = libraries.rocblas;
  };
  nativeCompilerRoot = if useNativeSdk then prospectiveSdk.candidate else null;
  sdk = if useNativeSdk then nativeCompilerRoot else builtins.storePath rocmStore;
  ancillary = if !useNativeSdk then {} else import ./native-ancillary.nix {
    inherit pkgs sourcePlan buildJobs rocfftSqliteHash;
    librariesHash = sourceHashes.libraries;
    compilerRoot = nativeCompilerRoot;
    nativeRuntime = runtime.candidate;
    nativeBlas = libraries.rocblas;
    nativeSolver = libraries.rocsolver;
    systemOwners = builtins.intersectAttrs { rocmCore = null; amdsmi = null; rocprofilerRegister = null; } systemsAncillary;
  };
  systemsAncillary = if !useNativeSdk then {} else import ./native-systems-ancillary.nix {
    inherit pkgs sourcePlan buildJobs;
    systemsHash = sourceHashes.systems;
    compilerRoot = nativeCompilerRoot;
    nativeRuntime = runtime.candidate;
  };
  libhipcxx = if !useNativeSdk then null else import ./native-libhipcxx.nix {
    inherit pkgs buildJobs;
    sourceHash = sdkSourceHashes.libhipcxx;
    compilerRoot = nativeCompilerRoot;
    nativeRuntime = runtime.candidate;
  };
  owners = ancillary // systemsAncillary // (if libhipcxx == null then {} else { inherit libhipcxx; }) // {
    runtime = runtime.candidate;
    inherit (libraries) rocblas miopen rocsolver;
  };
  compose = components: import ./native-prefix.nix {
    inherit pkgs components;
    bootstrapPrefix = "${sdk}/core-10.1";
  };
  cgetBase = if cgetSourceHashes == null then null else import ./native-cget-base.nix {
    inherit pkgs buildJobs;
    recipeHash = cgetSourceHashes.recipes;
    compilerPrefix = "${sdk}/core-10.1";
  };
  cgetDeps = if cgetSourceHashes == null || cgetBuildPython == null then null else
    import ./native-cget-deps.nix {
      inherit pkgs buildJobs migraphxEigenHash;
      sourceHashes = cgetSourceHashes;
      compilerPrefix = "${sdk}/core-10.1";
      buildPython = cgetBuildPython;
    };
  libraryPrefix = compose owners;
  migraphx = if migraphxInputs == null then null else
    import ./native-migraphx.nix (migraphxInputs // (if cgetDeps == null then {} else {
      dependencyOwners = cgetDeps.migraphx;
    }) // {
      inherit pkgs sourcePlan buildJobs;
      schakaHash = sourceHashes.schaka;
      patchedSource = libraries.migraphxPatchedSource;
      buildPrefix = libraryPrefix;
    });
  frameworkPrefix = if migraphx == null then null else
    compose (owners // { inherit migraphx; shim = shim; });
  frameworks = if frameworkInputs == null then null else
    import ./native-frameworks.nix (frameworkInputs // {
      inherit pkgs sourcePlan sourceHashes buildJobs;
      buildPrefix = frameworkPrefix;
    });
  final = if finalPython == null then null else import ./native-final.nix {
    inherit pkgs;
    prefix = frameworkPrefix;
    runtimePython = finalPython;
    schakaSource = schaka;
    inherit runtimePythonLock runtimePythonWheelhouse runtimePythonArchiveLock;
    wheels = frameworks // { triton = triton.wheel; };
  };
  prospectiveSdk = if sdkSourceHashes == null then null else import ./native-sdk.nix {
    inherit pkgs buildJobs;
    sourceHashes = sdkSourceHashes;
  };
  triton = import ./native-triton.nix (common // {
    tritonHash = sourceHashes.triton;
    llvmRepo = tritonLLVM.repo;
    llvmRev = tritonLLVM.rev;
    llvmHash = tritonLLVM.hash;
    buildPython = tritonBuildPython;
    buildPythonLock = tritonBuildPythonLock;
    buildPythonWheelhouse = tritonBuildPythonWheelhouse;
    buildPythonArchiveLock = tritonBuildPythonArchiveLock;
  });
in
assert plan.source_revision == rev;
assert !useNativeSdk || sdkSourceHashes != null;
assert useNativeSdk || rocmStore != null;
assert frameworkInputs == null || migraphxInputs != null;
assert miopenDeps != null || cgetDeps != null;
assert finalPython == null || frameworkInputs != null;
{
  rocrClrPatchedSource = runtime.patchedSource;
  rocrClr = runtime.candidate;
  rocblasPatchedSource = libraries.patched.rocblas;
  miopenPatchedSource = libraries.patched.miopen;
  rocsolverPatchedSource = libraries.patched.rocsolver;
  migraphxPatchedSource = libraries.migraphxPatchedSource;
  inherit (libraries) rocblas miopen rocsolver;
  sgemmShim = shim;
  tritonPatchedSource = triton.patchedSource;
  tritonLLVM = triton.llvm;
  tritonWheel = triton.wheel;
  inherit libraryPrefix ancillary systemsAncillary;
} // (if migraphx == null then {} else { inherit migraphx frameworkPrefix; })
  // (if frameworks == null then {} else frameworks)
  // (if final == null then {} else { runtimeCandidate = final; })
  // (if prospectiveSdk == null then {} else { nativeCompilerCandidate = prospectiveSdk.candidate; })
  // (if libhipcxx == null then {} else { inherit libhipcxx; })
  // (if cgetBase == null then {} else { cgetBzip2 = cgetBase.bzip2; cgetSqlite = cgetBase.sqlite; })
  // (if cgetDeps == null then {} else { cgetMiopen = cgetDeps.miopen; cgetMigraphx = cgetDeps.migraphx; })
# No stable release or GPU activation. Native SDK selection is explicit and
# does not fall back to an imported compiler; ancillary closure still needs build validation.
