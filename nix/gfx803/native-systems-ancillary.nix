# Prospective native host-side ROCm owners, separate from device kernels.
# No hardware queries, service activation, or host install.
{ pkgs, sourcePlan, systemsHash, compilerRoot, nativeRuntime, buildJobs ? 2 }:
let
  lib = pkgs.lib;
  plan = builtins.fromJSON (builtins.readFile sourcePlan);
  pin = plan.sources.ROCM_SYSTEMS_REF;
  src = pkgs.fetchgit {
    url = "https://github.com/ROCm/rocm-systems.git";
    rev = pin.rev;
    hash = systemsHash;
    fetchSubmodules = false;
    leaveDotGit = false;
  };
  sdk = "${compilerRoot}/core-10.1";
  mk = { name, blob, marker, flags ? [], inputs ? [], check ? "", parentOwners ? {}, runtimeRequired ? true }:
    let
      view = if !runtimeRequired then sdk else import ./native-prefix.nix {
        inherit pkgs;
        bootstrapPrefix = sdk;
        components = parentOwners // { runtime = nativeRuntime; };
      };
      prefixes = lib.concatStringsSep ";" (map toString (builtins.attrValues parentOwners ++ [ view ]));
    in pkgs.runCommand "gfx803-${name}-native-system-candidate" {
      nativeBuildInputs = with pkgs; [ cmake ninja git coreutils pkg-config python312 stdenv.cc ];
      buildInputs = inputs ++ builtins.attrValues parentOwners;
      dontStrip = true;
      dontPatchELF = true;
    } ''
      set -euo pipefail
      export HOME="$TMPDIR" CMAKE_POLICY_VERSION_MINIMUM=3.5
      export ROCM_PATH="${view}" HIP_PATH="${view}"
      export HIP_CLANG_PATH="${view}/llvm/bin" HIP_PLATFORM=amd
      export PATH="${view}/bin:$HIP_CLANG_PATH:$PATH"
      export CC="${sdk}/llvm/bin/clang" CXX="${sdk}/llvm/bin/clang++"
      export CUDA_VISIBLE_DEVICES="" HIP_VISIBLE_DEVICES="" ROCR_VISIBLE_DEVICES=""
      export PYTHONNOUSERSITE=1 PIP_NO_INDEX=1
      mkdir -p "$out/share/gfx803"
      test "$(git hash-object "${src}/projects/${name}/CMakeLists.txt")" = "${blob}"
      cp -R --no-preserve=mode,ownership "${src}/projects/${name}" "$TMPDIR/source"
      chmod -R u+w "$TMPDIR/source"
      cmake -S "$TMPDIR/source" -B "$TMPDIR/build" -G Ninja \
        -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$out" -DCMAKE_INSTALL_LIBDIR=lib \
        "-DCMAKE_PREFIX_PATH=${prefixes}" -DFETCHCONTENT_FULLY_DISCONNECTED=ON \
        -DBUILD_SHARED_LIBS=ON -DBUILD_TESTS=OFF -DBUILD_TESTING=OFF \
        "-DROCM_PATH=${view}" ${lib.escapeShellArgs flags} 2>&1 | tee "$TMPDIR/configure.log"
      cp "$TMPDIR/configure.log" "$out/share/gfx803/configure.log"
      cmake --build "$TMPDIR/build" -j${toString buildJobs} 2>&1 | tee "$out/share/gfx803/build.log"
      cmake --install "$TMPDIR/build"
      test -f "$out/${marker}"
      ${check}
      printf '%s\n' "${pin.rev}" > "$out/share/gfx803/upstream-revision"
      printf '%s\n' "${blob}" > "$out/share/gfx803/cmake-blob"
      printf '%s\n' 'prospective native system component; no hardware query or release' > "$out/share/gfx803/ADMISSION"
    '';
  rocmCore = mk {
    name = "rocm-core"; blob = "2442ddbb9726c98775913335224c53a128567b15";
    marker = "lib/librocm-core.so"; runtimeRequired = false; flags = [ "-DROCM_VERSION=10.1.0" "-DROCM_LIBPATCH_VERSION=0" "-DDISABLE_CPACK=ON" ];
    check = ''test "$(cat "$out/.info/version")" = 10.1.0'';
  };
  amdsmi = mk {
    name = "amdsmi"; blob = "e93620776b89b435f4f4987ee2c48692fc469275";
    marker = "lib/libamd_smi.so";
    inputs = with pkgs; [ libdrm libnl libmnl ];
    # GPU-only management library. Do not fetch ESMI or regenerate wrapper.
    flags = [ "-DENABLE_ESMI_LIB=OFF" "-DBUILD_PYTHON_WHEEL=OFF" "-DBUILD_WRAPPER=OFF"
      "-DBUILD_CLI=OFF" "-DBUILD_RUST_WRAPPER=OFF" "-DENABLE_LDCONFIG=OFF"
      "-DAMDSMI_SYSTEM_PYTHON_SITELIB=/lib/python3.12/site-packages" ];
    check = ''test -f "$out/share/amd_smi/amdsmi/__init__.py"'';
  };
  rocminfo = mk {
    name = "rocminfo"; blob = "a24ea1552e01f9f4f517aa1d55d5593cf5b9662c";
    marker = "bin/rocminfo";
    inputs = [ nativeRuntime ];
  };
  rocmSmi = mk {
    name = "rocm-smi-lib"; blob = "dd330d0d75c74ecf8b209f16c769d67ab190a72e";
    marker = "lib/librocm_smi64.so";
    inputs = [ pkgs.libdrm ];
  };
  rocprofilerRegister = mk {
    name = "rocprofiler-register"; blob = "b01485ac269664cbfb8fdcd05bcc495415fc3ef0";
    marker = "lib/librocprofiler-register.so"; runtimeRequired = false;
    inputs = [ pkgs.glog pkgs.fmt ];
    flags = [ "-DROCPROFILER_REGISTER_BUILD_GLOG=OFF" "-DROCPROFILER_REGISTER_BUILD_FMT=OFF"
      "-DROCPROFILER_REGISTER_BUILD_TESTS=OFF" "-DROCPROFILER_REGISTER_BUILD_SAMPLES=OFF" ];
  };
  rccl = mk {
    name = "rccl"; blob = "03e458c2b0e12ce687c309c3dbd4c8afcb2678e2";
    marker = "lib/librccl.so";
    parentOwners = { inherit rocmCore amdsmi rocmSmi rocprofilerRegister; };
    inputs = with pkgs; [ fmt numactl libdrm ];
    # Genuine gfx803 attempt, not a supported-architecture substitution.
    flags = [ "-DGPU_TARGETS=gfx803" "-DAMDGPU_TARGETS=gfx803"
      "-DCMAKE_HIP_ARCHITECTURES=gfx803" "-DEXPLICIT_ROCM_VERSION=10.1.0"
      "-DBUILD_LOCAL_GPU_TARGET_ONLY=OFF"
      "-DINSTALL_DEPENDENCIES=OFF" "-DBUILD_TESTS=OFF"
      "-DENABLE_MSCCLPP=OFF" "-DENABLE_MSCCL_KERNEL=OFF"
      "-DENABLE_DEVICE_LINKER=OFF" "-DGENERATE_SYM_KERNELS=OFF"
      "-DENABLE_ROCSHMEM=OFF" "-DENABLE_ROCSHMEM_GIN=OFF"
      "-DROCTX=OFF" "-DBUILD_NCCL4PY=OFF" ];
    check = ''
      grep -Eq '^GPU_TARGETS:[^=]+=gfx803
    name = "hipfile"; blob = "6cfebbb340421b23aed5239fb79d841b519b04df";
    marker = "lib/libhipfile.so";
    parentOwners = { inherit rocmCore rocprofilerRegister; };
    inputs = [ nativeRuntime ];
    flags = [ "-DROCM_VERSION=10.1.0" "-DCMAKE_HIP_ARCHITECTURES=gfx803"
      "-DCMAKE_HIP_COMPILER=${sdk}/llvm/bin/clang++"
      "-DAIS_INSTALL_EXAMPLES=OFF" "-DAIS_INSTALL_TOOLS=OFF"
      "-DAIS_INSTALL_TESTS=OFF" "-DHIPFILE_ROCPROFILER_REGISTER=ON" ];
  };
in
assert pin.repo == "ROCm/rocm-systems";
assert pin.rev == "7da43026e4f2ef7600433c38c820732f7a205d22";
{ inherit rocmCore amdsmi rocminfo rocmSmi rocprofilerRegister hipfile rccl; }
 "$TMPDIR/build/CMakeCache.txt"
      grep -Fq 'Compiling for gfx803' "$TMPDIR/configure.log"
      "${sdk}/llvm/bin/llvm-readobj" --sections "$out/lib/librccl.so" > "$out/share/gfx803/sections.txt"
      grep -Fq .hip_fatbin "$out/share/gfx803/sections.txt"
      "${sdk}/llvm/bin/llvm-objdump" --offloading "$out/lib/librccl.so" > "$out/share/gfx803/offload.txt"
      grep -Eq '(^|[^[:alnum:]_])gfx803([^[:alnum:]_]|$)' "$out/share/gfx803/offload.txt"
    '';
  };
  hipfile = mk {
    name = "hipfile"; blob = "6cfebbb340421b23aed5239fb79d841b519b04df";
    marker = "lib/libhipfile.so";
    parentOwners = { inherit rocmCore rocprofilerRegister; };
    inputs = [ nativeRuntime ];
    flags = [ "-DROCM_VERSION=10.1.0" "-DCMAKE_HIP_ARCHITECTURES=gfx803"
      "-DCMAKE_HIP_COMPILER=${sdk}/llvm/bin/clang++"
      "-DAIS_INSTALL_EXAMPLES=OFF" "-DAIS_INSTALL_TOOLS=OFF"
      "-DAIS_INSTALL_TESTS=OFF" "-DHIPFILE_ROCPROFILER_REGISTER=ON" ];
  };
in
assert pin.repo == "ROCm/rocm-systems";
assert pin.rev == "7da43026e4f2ef7600433c38c820732f7a205d22";
{ inherit rocmCore amdsmi rocminfo rocmSmi rocprofilerRegister hipfile; }
