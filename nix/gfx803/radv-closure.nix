# Vulkan-only userspace closure. Never inject Schaka HIP/LLVM into RADV.
# Reuse locked nixpkgs; this is a new Mesa candidate, not the historical ELF.
{ pkgs }:
let
  mesa = pkgs.mesa;
  loader = pkgs.vulkan-loader;
  python = pkgs.python312.withPackages (ps: [ ps.numpy ps.vulkan ]);
  tools = [ pkgs.git pkgs.coreutils pkgs.shaderc pkgs.spirv-tools ];
  closure = pkgs.closureInfo { rootPaths = [ mesa loader python ] ++ tools; };
in pkgs.runCommand "gfx803-radv-nix-closure" {
  nativeBuildInputs = [ pkgs.python312 pkgs.glibc.bin pkgs.coreutils ];
} ''
  mkdir -p "$out/bin" "$out/share/gfx803"
  export DRIVER="${mesa}/lib/libvulkan_radeon.so"
  export LOADER="${loader}/lib/libvulkan.so.1"
  export BUNDLE="$out"
  export STORE_PATHS="${closure}/store-paths" MESA_VERSION="${mesa.version}"
  test -f "$DRIVER"; test -f "$LOADER"
  unset LD_LIBRARY_PATH LD_PRELOAD LD_AUDIT
  ldd "$DRIVER" > "$out/share/gfx803/driver-ldd.txt"
  ldd "$LOADER" > "$out/share/gfx803/loader-ldd.txt"
  ${pkgs.python312}/bin/python - <<'PY'
  import hashlib,json,os,re
  from pathlib import Path
  root=Path(os.environ["BUNDLE"]); share=root/"share/gfx803"
  driver=Path(os.environ["DRIVER"]).resolve(strict=True)
  loader=Path(os.environ["LOADER"]).resolve(strict=True)
  roots=sorted(set(Path(os.environ["STORE_PATHS"]).read_text().splitlines()))
  def inside(p):return any(p.is_relative_to(Path(r)) for r in roots)
  assert inside(driver) and inside(loader)
  deps=set()
  for name in ("driver-ldd.txt","loader-ldd.txt"):
      for line in (share/name).read_text().splitlines():
          assert "not found" not in line,line
          match=re.search(r"(?:=>\s*)?(/\S+)\s+\(0x",line)
          if match:
              p=Path(match[1]).resolve(strict=True)
              assert inside(p),str(p)
              deps.add(str(p))
          else:
              assert not line.strip() or line.strip().startswith("linux-vdso"),line
  assert deps, "no resolved dependencies"
  candidates=list(Path("${mesa}/share/vulkan/icd.d").glob("radeon_icd*.json"))
  assert len(candidates)==1,candidates
  icd=json.loads(candidates[0].read_text())
  icd["ICD"]["library_path"]=str(driver)
  icd_path=share/"radeon_icd.json"
  icd_path.write_text(json.dumps(icd,sort_keys=True)+"\n")
  def sha(p):
      with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
  doc=dict(schema="gfx803.radv-nix-closure.v1",mesa_version=os.environ["MESA_VERSION"],
      driver=str(driver),driver_sha256=sha(driver),loader=str(loader),loader_sha256=sha(loader),
      icd=str(icd_path),icd_sha256=sha(icd_path),store_paths=roots,
      linked_dependencies=sorted(deps),gpu_executed=False,physical_retirement_certified=False)
  (share/"runtime.json").write_text(json.dumps(doc,indent=2,sort_keys=True)+"\n")
  PY
  cat > "$out/bin/gfx803-radv-python" <<EOF
#!${pkgs.bash}/bin/bash
set -euo pipefail
unset LD_LIBRARY_PATH LD_PRELOAD LD_AUDIT NIX_LD NIX_LD_LIBRARY_PATH
unset PYTHONHOME PYTHONPATH VK_ADD_DRIVER_FILES VK_LOADER_DRIVERS_SELECT VK_LOADER_DRIVERS_DISABLE
unset VK_INSTANCE_LAYERS VK_LAYER_PATH VK_ADD_LAYER_PATH RADV_QUEUE_DISABLE
export PYTHONNOUSERSITE=1
export VK_DRIVER_FILES="$out/share/gfx803/radeon_icd.json"
export VK_ICD_FILENAMES="\$VK_DRIVER_FILES"
export VK_LOADER_LAYERS_DISABLE='~all~'
export GFX803_RADV_RUNTIME="$out/share/gfx803/runtime.json"
export PATH="${pkgs.lib.makeBinPath tools}:\$PATH"
exec ${python}/bin/python "\$@"
EOF
  chmod 0555 "$out/bin/gfx803-radv-python"
''
