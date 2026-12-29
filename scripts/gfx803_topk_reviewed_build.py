#!/usr/bin/env python3
"""Prepare/build Schaka PR8's exact reviewed wheel, CPU build only, no publication.

Reuse the original upstream Dockerfile/bake target and build script. Require
immutable base and MIGraphX images, matching original component pins, clean
review checkout, and actual wheel/build-log evidence. No GPU admission.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import zipfile

from gfx803_component_graph import parse_pins
from gfx803_101_release_assembly import IMAGE, SOURCE_REV, TORCH_REV, store_path

REVIEW = "31606972555846a3d5ba15fc4abcc1d01cb09ef7"
OWNERS = {
    "docker-bake.hcl": "fd9740a78cc9efee3f57de269dd5ee88ab837529",
    "docker/pytorch.Dockerfile": "3ff9f6eb5a23a042c08b624cba1eaa3e356ca259",
    "scripts/build/pytorch.sh": "ce9dc5cedc2b9389ed9b68e8556bb03e812e1134",
    "patches/pytorch/apply-gfx803-topk-sort-fallback.sh": "c6bcbcfd8012377ab3ef391488d4d817d068c3fb",
    "patches/pytorch/gfx803-topk-sort-fallback.patch": "1b92f9a5edf1166a345ce8ef80b2f4ea8147de25",
}
BASE_RE = r"(?:docker\.io/)?rocm/dev-ubuntu-26\.04@sha256:[0-9a-f]{64}"
MIG_RE = r"ghcr\.io/schaka/rocm-migraphx-builder@sha256:[0-9a-f]{64}"

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def run_json(cmd, **kwargs):
    return json.loads(subprocess.check_output(cmd, **kwargs))

def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()

def source(root):
    require(git(root, "rev-parse", "HEAD") == REVIEW, "exact reviewed PR8 commit required")
    require(not git(root, "status", "--porcelain", "--untracked-files=all"),
            "review build checkout must be clean")
    result = {}
    for path, expected in OWNERS.items():
        actual = git(root, "hash-object", path)
        require(actual == git(root, "rev-parse", "HEAD:" + path)
                and (expected is None or actual == expected), "review source drift: " + path)
        result[path] = dict(git_blob=actual, sha256=sha(root / path))
    return result

def pin_inputs(manifest, base, mig):
    require(manifest.get("image_ref") == IMAGE and manifest.get("upstream_revision") == SOURCE_REV,
            "original imported runtime manifest required")
    stamped = manifest["provenance"]["published_component_pins"]
    pins = parse_pins(stamped)
    require(pins["PYTORCH_REF"] == TORCH_REV, "wrong PyTorch source")
    require(re.fullmatch(BASE_RE, base) and re.fullmatch(MIG_RE, mig),
            "immutable base and MIGraphX image digest references required")
    return stamped, pins

def validate_mig(info, ref, pins):
    labels = info.get("Labels") or {}
    require(info.get("Digest") == ref.split("@",1)[1]
            and labels.get("io.rocm.gfx803.source-rev") == SOURCE_REV
            and labels.get("io.rocm.gfx803.line") == "rocm10.1"
            and labels.get("io.rocm.gfx803.stage") == "migraphx"
            and parse_pins(labels.get("io.rocm.gfx803.pins")) == pins,
            "MIGraphX image must match original component pin graph")

def wheel_info(path):
    with zipfile.ZipFile(path) as z:
        member = "torch/lib/libtorch_hip.so"
        require(z.namelist().count(member) == 1, "expected exactly one HIP library")
        meta = [n for n in z.namelist() if n.endswith(".dist-info/METADATA")]
        require(len(meta) == 1, "wheel metadata identity")
        m = z.read(meta[0]).decode()
        require("Name: torch\n" in m and "Version: 2.14.0+gitd70fd61\n" in m,
                "wrong torch version")
        with z.open(member) as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
    return dict(path=str(path), sha256=sha(path), hip_member_sha256=digest)

def write_new(path, row):
    with path.open("x") as f:
        json.dump(row, f, indent=2, allow_nan=False)
        f.write("\n")

def verify_bake(plan, base, mig, pins, output):
    t = plan["target"]["pytorch-wheels"]
    require(t["dockerfile"] == "docker/pytorch.Dockerfile" and t["target"] == "wheels"
            and t["contexts"]["migraphx"] == "docker-image://" + mig
            and t["contexts"]["python-base"] == "target:python-base"
            and plan["target"]["python-base"]["args"]["BASE_IMAGE"] == base,
            "effective bake contexts differ")
    args = t["args"]
    require(all(args[k] == v for k,v in dict(ROCM_ARCH="gfx803", PYTORCH_SHA=TORCH_REV,
            TENSOR_TOPK_OPT_LEVEL="-O0", GFX803_SOURCE_REV=REVIEW, GFX803_LINE="rocm10.1",
            GFX803_PINS=pins).items()), "effective build flags differ")
    require(t.get("no-cache") is True and not t.get("cache-to"),
            "review build must not reuse stale build layers or publish cache")
    # buildx print versions represent output as either strings or objects.
    outputs = t["output"]
    require(len(outputs) == 1, "one local wheel export required")
    o = outputs[0]
    require(o == "type=local,dest=" + str(output)
            or (isinstance(o,dict) and o.get("type") == "local" and o.get("dest") == str(output)),
            "local-only wheel export required")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--review-root", type=Path, required=True)
    p.add_argument("--import-manifest", type=Path, required=True)
    p.add_argument("--base-image", required=True)
    p.add_argument("--migraphx-image", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--execute", action="store_true", help="local CPU build; no GPU devices")
    a = p.parse_args()
    root = a.review_root.resolve(strict=True)
    out = a.out.resolve()
    require(not out.is_relative_to(root), "output must be outside clean review checkout")
    owners = source(root)
    manifest = json.loads(a.import_manifest.read_bytes())
    stamped,pins = pin_inputs(manifest,a.base_image,a.migraphx_image)
    rocm = store_path(manifest["store_paths"]["rocm"])
    venv = store_path(manifest["store_paths"]["venv"])
    require(rocm.is_dir() and venv.is_dir(), "original imported runtime roots must exist")
    out.mkdir(parents=True,exist_ok=False)
    output = out / "wheels"
    overrides = out / "bake-override.json"
    write_new(overrides,{"target":{"pytorch-wheels":{"contexts":{
        "migraphx":"docker-image://"+a.migraphx_image},
        "output":["type=local,dest="+str(output)]}}})
    env = dict(os.environ, ROCM_ARCH="gfx803", ROCM_VERSION="10.1.0", LINE="rocm10.1",
               BASE_IMAGE=a.base_image, PYTORCH_SHA=TORCH_REV, PYTORCH_REF="release/2.14",
               TENSOR_TOPK_OPT_LEVEL="-O0", GFX803_SOURCE_REV=REVIEW, GFX803_PINS=stamped,
               NO_CACHE="true", REGISTRY_CACHE="false", WITH_MIGRAPHX_IMAGE="true")
    cmd = ["docker","buildx","bake","--file","docker-bake.hcl","--file",str(overrides)]
    effective = run_json(cmd+["--print","pytorch-wheels"],cwd=root,env=env)
    verify_bake(effective,a.base_image,a.migraphx_image,stamped,output)
    write_new(out/"bake-plan.json",effective)
    record = dict(schema="gfx803.topk-reviewed-build.v1",review_head=REVIEW,
                  pytorch_source=TORCH_REV,topk_opt="-O0",source_owners=owners,
                  base_image=a.base_image,migraphx_image=a.migraphx_image,
                  original_import_manifest_sha256=sha(a.import_manifest),
                  original_image=IMAGE,component_pins=pins,
                  rocm_store=str(rocm),venv_store=str(venv),
                  bake_plan_sha256=sha(out/"bake-plan.json"),
                  gpu_executed=False,release_admitted=False)
    write_new(out/"plan.json",record)
    if not a.execute:
        print("CPU build plan only:",out)
        return
    for name,ref in (("base",a.base_image),("migraphx",a.migraphx_image)):
        info = run_json(["skopeo","inspect","--override-os","linux","--override-arch","amd64","docker://"+ref])
        require(info.get("Digest")==ref.split("@",1)[1],"image digest mismatch")
        if name=="migraphx":validate_mig(info,ref,pins)
        write_new(out/(name+"-inspect.json"),info)
    log = out/"build.log"
    with log.open("xb") as f:
        subprocess.run(cmd+["--progress=plain","pytorch-wheels"],cwd=root,env=env,
                       stdout=f,stderr=subprocess.STDOUT,check=True)
    text = log.read_text(errors="replace")
    require("gfx803-topk-sort-fallback.patch applied and verified" in text
            and re.search(r"PyTorch build: arch gfx803, .*TensorTopK at -O0",text),
            "missing actual patch application/compile flag evidence")
    require(source(root)==owners,"review source changed during build")
    wheels = list(output.rglob("torch-*.whl"))
    require(len(wheels)==1,"exactly one exported torch wheel required")
    wheel = wheel_info(wheels[0])
    store = subprocess.check_output(["nix-store","--add-fixed","sha256",str(wheels[0])],
                                    text=True).strip()
    require(sha(store)==wheel["sha256"],"Nix wheel bytes changed")
    record.update(build_returncode=0,build_log_sha256=sha(log),wheel=wheel,wheel_store=store,
                  wheel_sha256=wheel["sha256"],hip_member_sha256=wheel["hip_member_sha256"],
                  base_inspect_sha256=sha(out/"base-inspect.json"),
                  migraphx_inspect_sha256=sha(out/"migraphx-inspect.json"))
    write_new(out/"build-receipt.json",record)
    print("Reviewed wheel built; GPU acceptance outstanding:",store)

if __name__=="__main__":
    main()
