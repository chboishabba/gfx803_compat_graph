# Candidate-only assembly: explicit wheels, no index or promotion.
{ pkgs, prefix, wheels, runtimePython, schakaSource, runtimePythonLock ? null, runtimePythonWheelhouse ? null, runtimePythonArchiveLock ? null }:
let
  lib = pkgs.lib;
  names = [ "pytorch" "torchvision" "torchaudio" "ort" "triton" "vllm" ];
  helper = ../../scripts/gfx803_native_framework_recipe.py;
  wheelMap = pkgs.writeText "gfx803-native-wheel-owners.json"
    (builtins.toJSON (lib.mapAttrs (_: v: toString v) wheels));
in
assert runtimePythonArchiveLock == null || runtimePythonWheelhouse != null;
assert lib.sort builtins.lessThan (builtins.attrNames wheels) == lib.sort builtins.lessThan names;
pkgs.runCommand "gfx803-native-runtime-candidate" {
  nativeBuildInputs = [ pkgs.python312 runtimePython pkgs.binutils pkgs.coreutils pkgs.findutils pkgs.gnugrep ];
  dontStrip = true;
  dontPatchELF = true;
} ''
  set -euo pipefail
  export HOME="$TMPDIR" PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
  export PIP_NO_INDEX=1 PIP_DISABLE_PIP_VERSION_CHECK=1
  export CUDA_VISIBLE_DEVICES="" HIP_VISIBLE_DEVICES="" ROCR_VISIBLE_DEVICES=""
  export TORCH_BLAS_PREFER_HIPBLASLT=0
  unset LD_PRELOAD LD_AUDIT LD_LIBRARY_PATH PYTHONPATH PYTHONHOME PYTHONUSERBASE PYTHONSTARTUP AMDSMI_LIB_OVERRIDE
  mkdir -p "$out/site" "$out/bin" "$out/share/gfx803"
  cp ${wheelMap} "$out/share/gfx803/wheel-owners.json"
  cp ${prefix}/share/gfx803/prefix.json "$out/share/gfx803/prefix.json"
  ${pkgs.python312}/bin/python - "$out" ${helper} <<'PY'
import importlib.util, json, pathlib, sys
out = pathlib.Path(sys.argv[1])
spec = importlib.util.spec_from_file_location("recipe", sys.argv[2])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
owners = json.loads((out / "share/gfx803/wheel-owners.json").read_text())
rows = {k: m.wheel(k, pathlib.Path(v) / "wheels") for k, v in owners.items()}
assert len({v["distribution"] for v in rows.values()}) == len(rows)
with (out / "share/gfx803/wheels.json").open("x") as f:
    json.dump(rows, f, indent=2, sort_keys=True)
with (out / "share/gfx803/wheels.list").open("x") as f:
    for row in rows.values():
        f.write(row["wheel"] + "\n")
PY
  mapfile -t wheelFiles < "$out/share/gfx803/wheels.list"
  ${runtimePython}/bin/python -c 'import sys; assert sys.version_info[:2] == (3,12)'
  ${runtimePython}/bin/python ${../../scripts/gfx803_python_closure.py} --snapshot \
    ${lib.optionalString (runtimePythonLock != null) "--expect ${runtimePythonLock}"} \
    ${lib.optionalString (runtimePythonWheelhouse != null) "--archive-dir ${runtimePythonWheelhouse} --archive-out \"$out/share/gfx803/runtime-python-archives.json\""} \
    ${lib.optionalString (runtimePythonArchiveLock != null) "--archive-lock ${runtimePythonArchiveLock}"} \
    --out "$out/share/gfx803/runtime-python-inputs.json"
  ${runtimePython}/bin/python -m pip install --no-index --no-deps --target "$out/site" "''${wheelFiles[@]}"
  for path in model_executor/layers/libgfx803gemm.so \
      model_executor/layers/libgfx803gemv_m.so v1/attention/ops/libgfx803attn.so; do
    test -s "${wheels.vllm}/kernels/$path"
    test -d "$(dirname "$out/site/vllm/$path")"
    test ! -e "$out/site/vllm/$path"
    cp "${wheels.vllm}/kernels/$path" "$out/site/vllm/$path"
  done
  ln -s "${prefix}" "$out/rocm"
  find -L "${prefix}" -name 'migraphx.cpython-312-*.so' -type f > "$TMPDIR/mig-modules"
  test -s "$TMPDIR/mig-modules"
  migDirs="$(while IFS= read -r file; do dirname "$file"; done < "$TMPDIR/mig-modules" | sort -u | paste -sd:)"
  amdSmiLib="$(${pkgs.python312}/bin/python - "$out/share/gfx803/prefix.json" <<'PY'
import json, pathlib, sys
owners = json.loads(pathlib.Path(sys.argv[1]).read_text())['component_owners']
if 'amdsmi' in owners:
    p = pathlib.Path(owners['amdsmi']) / 'lib/libamd_smi.so'
    assert p.is_file(), p
    print(p)
PY
  )"
  test -s "${prefix}/lib/libgfx803_sgemm_shim.so"
  substitute ${../../scripts/gfx803-native-python.in} "$out/bin/gfx803-native-python" \
    --replace-fail '@bash@' '${pkgs.bash}' \
    --replace-fail '@out@' "$out" \
    --replace-fail '@prefix@' '${prefix}' \
    --replace-fail '@migDirs@' "$migDirs" \
    --replace-fail '@amdSmiLib@' "$amdSmiLib" \
    --replace-fail '@runtimePython@' '${runtimePython}'
  chmod 0555 "$out/bin/gfx803-native-python"
  ln -s "${runtimePython}" "$out/runtime-python"
  # Audit the same installed consumer entry point with visibility disabled.
  # The launcher itself does not grant admission or change visibility.
  # Schaka final-vllm.sh explicitly installs only common requirements,
  # not the unqualified ROCm extras. Check this exact transitive scope.
  "$out/bin/gfx803-native-python" ${../../scripts/gfx803_python_closure.py} \
    --common "${schakaSource}/vllm/requirements/common.txt" \
    --rocm "${schakaSource}/vllm/requirements/rocm.txt" \
    --out "$out/share/gfx803/python-selected-closure.json"
  "$out/bin/gfx803-native-python" - <<'PY' > "$out/share/gfx803/imports.txt"
import importlib.metadata as md
import json, os, pathlib
root = pathlib.Path(os.environ['out']).resolve()
receipts = json.loads((root / 'share/gfx803/wheels.json').read_text())
owners = json.loads((root / 'share/gfx803/prefix.json').read_text())['component_owners']
import torch
assert not torch.cuda.is_initialized()
assert torch.version.hip is not None
import torchvision, torchaudio, onnxruntime as ort, migraphx, triton, vllm
assert 'MIGraphXExecutionProvider' in ort.get_available_providers()
if 'amdsmi' in owners:
    assert os.environ['AMDSMI_LIB_OVERRIDE'] == str(pathlib.Path(owners['amdsmi']) / 'lib/libamd_smi.so')
import amdsmi
if 'amdsmi' in owners:
    assert pathlib.Path(amdsmi.__file__).resolve().is_relative_to(pathlib.Path(owners['amdsmi']).resolve()), amdsmi.__file__
assert not torch.cuda.is_initialized()
for module in (torch, torchvision, torchaudio, ort, triton, vllm):
    assert pathlib.Path(module.__file__).resolve().is_relative_to(root / 'site'), module.__file__
assert pathlib.Path(migraphx.__file__).resolve().is_relative_to(pathlib.Path(owners['migraphx']).resolve()), migraphx.__file__
for row in receipts.values():
    p = row['distribution']
    dist = md.distribution(p)
    assert dist.version == row['version'], p
    assert pathlib.Path(dist.locate_file('')).resolve().is_relative_to(root / 'site'), p
    print(p, dist.version)
(root / 'share/gfx803/import-maps.txt').write_text(pathlib.Path('/proc/self/maps').read_text())
PY
  # ldd runs without preloading the shim into the host-side receipt writer.
  export LD_LIBRARY_PATH="${prefix}/lib:$out/site/torch/lib"
  ${pkgs.python312}/bin/python - "$out" "${prefix}" "${pkgs.glibc.bin}/bin/ldd" ${../../scripts/gfx803_native_loader.py} <<'PY'
import importlib.util, json, pathlib, subprocess, sys
spec = importlib.util.spec_from_file_location('loader', sys.argv[4])
loader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(loader)
out, prefix, ldd = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
receipt = json.loads((prefix / "share/gfx803/prefix.json").read_text())
owners = {k: pathlib.Path(v).resolve() for k, v in receipt["component_owners"].items()}
compiler_root = pathlib.Path(receipt["bootstrap"]).resolve().parent
families = {"libhsa-runtime64": "runtime", "libhsakmt": "runtime", "libamdhip64": "runtime",
            "libhiprtc": "runtime", "libhiprtc-builtins": "runtime", "librocblas": "rocblas", "libMIOpen": "miopen",
            "librocsolver": "rocsolver", "libmigraphx": "migraphx", "libgfx803_sgemm_shim": "shim"}
for owner in ("rocrand", "hiprand", "rocfft", "hipfft", "rocsparse", "hipsparse", "hipblas", "hipsolver", "hipblaslt", "hipfile", "rccl"):
    stem = "lib" + owner
    if owner in owners:
        families[stem] = owner
for stem, owner in (("librocm-core", "rocmCore"), ("libamd_smi", "amdsmi"), ("librocm_smi64", "rocmSmi"), ("librocprofiler-register", "rocprofilerRegister")):
    if owner in owners:
        families[stem] = owner
required = {"runtime", "rocblas", "miopen", "rocsolver", "migraphx", "shim"}
ancillary = {"rocrand", "rocprim", "hiprand", "hipblasCommon", "hipcub", "rocthrust",
             "rocfft", "hipfft", "rocsparse", "hipsparse", "hipblas", "hipsolver",
             "rocmCore", "amdsmi", "rocminfo", "rocmSmi", "rocprofilerRegister", "hipfile", "hipblaslt", "rccl", "libhipcxx"}
assert set(owners) in (required, required | ancillary)
targets = [out / "site/torch/lib/libtorch_hip.so", prefix / "lib/libmigraphx.so",
           prefix / "lib/libgfx803_sgemm_shim.so"]
providers = sorted((out / "site/onnxruntime").rglob("*migraphx*.so"))
modules = sorted(owners["migraphx"].rglob("migraphx.cpython-312-*.so"))
assert providers, "missing ORT MIGraphX provider ELF"
assert modules, "missing MIGraphX Python ELF"
targets += providers + modules
for stem, owner in families.items():
    if owner in ancillary and owner in owners:
        targets.append(owners[owner] / "lib" / (stem + ".so"))
# Audit every installed host shared object, not just the three initial targets.
# Also include selected native component ELFs outside the Python wheels.
for base in [out / "site", *owners.values()]:
    for path in base.rglob("*.so*"):
        if path.is_file():
            with path.open("rb") as f:
                header = f.read(20)
            if header[:4] == b"\x7fELF" and header[5] == 1 and int.from_bytes(header[18:20],"little") == 62:
                targets.append(path)
owners["compiler"] = compiler_root
families.update(libamd_comgr="compiler", libamd_comgr64="compiler")
rows = {}
for target in sorted({p.resolve(strict=True) for p in targets}):
    assert target.is_file()
    result = subprocess.check_output([ldd, str(target)], text=True, timeout=90)
    loader.check_ldd(result, owners, families)
    rows[str(target)] = result
maps = (out / "share/gfx803/import-maps.txt").read_text()
mapped = loader.check_maps(maps, owners, families,
                          required=["libamd_smi"] if "amdsmi" in owners else [])
with (out / "share/gfx803/import-mapped-owners.json").open("x") as f:
    json.dump(mapped, f, indent=2)
with (out / "share/gfx803/loader.json").open("x") as f:
    json.dump(rows, f, indent=2, sort_keys=True)
PY
  printf '%s\n' 'candidate only; CPU assembly; no physical GPU acceptance, publication or release' > "$out/share/gfx803/ADMISSION"
''
