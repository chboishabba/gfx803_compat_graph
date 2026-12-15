# Source-native candidate build DAG. Not an accepted runtime or a release.
# Invoke with a retained source plan, fixed-output source hashes, an imported
# compiler SDK and explicit offline dependency inputs. No Docker build or GPU.
{ pkgs ? import <nixpkgs> {}, sourcePlan, sourceHashes, rocmStore, miopenDeps,
  tritonLLVM, tritonBuildPython, extraLibraryBuildInputs ? [], buildJobs ? 2 }:
let
  plan = builtins.fromJSON (builtins.readFile sourcePlan);
  rev = "8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78";
  common = { inherit pkgs sourcePlan buildJobs; schakaHash = sourceHashes.schaka; };
  schaka = pkgs.fetchgit {
    url = "https://github.com/Schaka/rocm-gfx803.git";
    rev = rev;
    hash = sourceHashes.schaka;
  };
  runtime = import ./native-rocr-clr.nix (common // {
    inherit rocmStore;
    systemsHash = sourceHashes.systems;
  });
  libraries = import ./native-libraries.nix (common // {
    inherit rocmStore miopenDeps;
    nativeRuntime = runtime.candidate;
    librariesHash = sourceHashes.libraries;
    migraphxHash = sourceHashes.migraphx;
    extraBuildInputs = extraLibraryBuildInputs;
  });
  shim = import ./native-sgemm-shim.nix {
    inherit pkgs rocmStore;
    # The existing shim derivation accepts a path or string; fetchgit is
    # already content-pinned, so pass its immutable output as a string.
    schakaSource = toString schaka;
    nativeRuntime = runtime.candidate;
    nativeBlas = libraries.rocblas;
  };
  triton = import ./native-triton.nix (common // {
    tritonHash = sourceHashes.triton;
    llvmRepo = tritonLLVM.repo;
    llvmRev = tritonLLVM.rev;
    llvmHash = tritonLLVM.hash;
    buildPython = tritonBuildPython;
  });
in
assert plan.source_revision == rev;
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
  # Do not expose a final or stable release while source-native ROCm SDK,
  # MIGraphX and the other framework build owners remain unimplemented.
}
