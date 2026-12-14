#!/usr/bin/env python3
"""Reviewed TopK delivery: resolve inputs, verify build, compose and seal Nix candidate.

No GPU submissions. Only publish explicitly, after the observed candidate
qualification is independently joined to the exact reviewed build bytes.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import gfx803_topk_reviewed_build as b
import gfx803_topk_display_compare as compare
import gfx803_topk_display_qualification as q
from gfx803_component_graph import parse_pins

ROOT=Path(__file__).resolve().parents[1]
BASE="docker.io/rocm/dev-ubuntu-26.04"
MIG="ghcr.io/schaka/rocm-migraphx-builder"
CASES=(2,3,6,7,8)

def read(path):
    return json.loads(Path(path).read_bytes())

def require(ok,msg):
    if not ok:raise ValueError(msg)

def inspect_image(ref):
    return b.run_json(["skopeo","inspect","--override-os","linux","--override-arch","amd64","docker://"+ref])

def resolve_ref(ref,repo,info):
    require(ref.startswith(repo+":") or ref.startswith(repo+"@sha256:"),"unexpected image repository")
    digest=info.get("Digest")
    require(isinstance(digest,str) and re.fullmatch(r"sha256:[0-9a-f]{64}",digest),"image digest missing")
    require("@" not in ref or ref.split("@",1)[1]==digest,"requested image digest differs")
    return repo+"@"+digest

def resolve(a):
    m=read(a.import_manifest)
    require(m.get("image_ref")==b.IMAGE and m.get("upstream_revision")==b.SOURCE_REV,
        "original import manifest required")
    pins=parse_pins(m["provenance"]["published_component_pins"])
    require(pins["PYTORCH_REF"]==b.TORCH_REV,"wrong PyTorch pin")
    base_info=inspect_image(a.base_ref);mig_info=inspect_image(a.mig_ref)
    base=resolve_ref(a.base_ref,BASE,base_info);mig=resolve_ref(a.mig_ref,MIG,mig_info)
    b.validate_mig(mig_info,mig,pins)
    b.pin_inputs(m,base,mig)
    a.output.mkdir(parents=True,exist_ok=False)
    b.write_new(a.output/"base-inspect.json",base_info)
    b.write_new(a.output/"migraphx-inspect.json",mig_info)
    doc=dict(schema="gfx803.reviewed-build-inputs.v1",base_image=base,migraphx_image=mig,
        original_import_manifest_sha256=b.sha(a.import_manifest),component_pins=pins,
        base_inspect_sha256=b.sha(a.output/"base-inspect.json"),
        migraphx_inspect_sha256=b.sha(a.output/"migraphx-inspect.json"),
        historical_build_inputs_proven=False,gpu_executed=False)
    b.write_new(a.output/"inputs.json",doc)
    print(json.dumps(doc,indent=2))

def verify_build(root):
    root=Path(root).resolve(strict=True)
    r=read(root/"build-receipt.json")
    p=read(root/"plan.json")
    require(r.get("schema")=="gfx803.topk-reviewed-build.v1" and r.get("review_head")==b.REVIEW
        and r.get("pytorch_source")==b.TORCH_REV and r.get("topk_opt")=="-O0"
        and r.get("build_returncode")==0 and r.get("gpu_executed") is False
        and r.get("release_admitted") is False and r.get("original_image")==b.IMAGE,
        "completed reviewed build required")
    require(all(r.get(k)==v for k,v in p.items()),"build plan/receipt mismatch")
    require(set(r["source_owners"])==set(b.OWNERS) and all(
        r["source_owners"][k]["git_blob"]==v for k,v in b.OWNERS.items()),
        "review source object mismatch")
    for filename,key in (("bake-plan.json","bake_plan_sha256"),("build.log","build_log_sha256"),
        ("base-inspect.json","base_inspect_sha256"),("migraphx-inspect.json","migraphx_inspect_sha256")):
        require(b.sha(root/filename)==r[key],"build artifact changed: "+filename)
    pins=r["component_pins"]
    stamped=read(root/"bake-plan.json")["target"]["pytorch-wheels"]["args"]["GFX803_PINS"]
    require(parse_pins(stamped)==pins and pins["PYTORCH_REF"]==b.TORCH_REV,"component pins mismatch")
    b.verify_bake(read(root/"bake-plan.json"),r["base_image"],r["migraphx_image"],stamped,root/"wheels")
    require(read(root/"base-inspect.json")["Digest"]==r["base_image"].split("@")[1],"base image changed")
    b.validate_mig(read(root/"migraphx-inspect.json"),r["migraphx_image"],pins)
    log=(root/"build.log").read_text(errors="replace")
    require("gfx803-topk-sort-fallback.patch applied and verified" in log
        and re.search(r"PyTorch build: arch gfx803, .*TensorTopK at -O0",log),"build log missing evidence")
    wheel=b.store_path(r["wheel_store"])
    w=b.wheel_info(wheel)
    require(w["sha256"]==r["wheel_sha256"]==r["wheel"]["sha256"]
        and w["hip_member_sha256"]==r["hip_member_sha256"]==r["wheel"]["hip_member_sha256"],
        "reviewed wheel bytes differ")
    for k in ("rocm_store","venv_store"):
        require(b.store_path(r[k]).is_dir(),"missing runtime root")
    return r

def verify_overlay(root,r):
    root=b.store_path(str(Path(root).resolve(strict=True)))
    embedded=root/"share/gfx803/reviewed-build-receipt.json"
    require(read(embedded)==r,"overlay embeds a different reviewed receipt")
    for k,link in (("rocm_store","rocm"),("venv_store","original-venv"),("wheel_store","pinned-wheel")):
        require((root/link).resolve()==Path(r[k]).resolve(),"overlay input differs: "+link)
    lib=root/"torch-site/torch/lib/libtorch_hip.so"
    require(b.sha(lib)==r["hip_member_sha256"],"overlay HIP digest differs")
    return root

def compose(a):
    r=verify_build(a.build)
    require(not a.output.exists(),"fresh output required")
    a.output.mkdir(parents=True)
    archive=b.run_json(["nix","flake","archive","--json",str(ROOT)])
    pkgs=archive["inputs"]["nixpkgs"]["path"]
    link=a.output/"overlay"
    cmd=["nix-build",str(ROOT/"nix/gfx803/schaka101-composed-candidate.nix"),
        "--arg","pkgs",'(import '+pkgs+' { system = "x86_64-linux"; })',
        "--argstr","rocmStore",r["rocm_store"],"--argstr","venvStore",r["venv_store"],
        "--argstr","wheelStore",r["wheel_store"],"--argstr","reviewedBuildReceipt",
        str((a.build/"build-receipt.json").resolve()),"-o",str(link.resolve())]
    with (a.output/"nix-build.log").open("xb") as f:
        subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
    overlay=verify_overlay(link,r)
    code=("import json,torch; print(json.dumps(dict(torch=torch.__version__,hip=torch.version.hip,"
          "file=torch.__file__,cuda_initialized=torch.cuda.is_initialized())))")
    raw=subprocess.check_output([str(overlay/"bin/gfx803-schaka101-python"),"-c",code],text=True,timeout=90)
    cpu=json.loads(raw.strip().splitlines()[-1])
    require(cpu["torch"]=="2.14.0+gitd70fd61" and cpu["hip"]=="7.16.26385"
        and Path(cpu["file"]).resolve().is_relative_to(overlay/"torch-site")
        and cpu["cuda_initialized"] is False,"CPU import identity differs")
    refs=subprocess.check_output(["nix-store","-q","--references",str(overlay)],text=True).splitlines()
    closure=subprocess.check_output(["nix","path-info","-r",str(overlay)],text=True).splitlines()
    require(str(overlay) in closure and all(r[k] in closure for k in ("rocm_store","venv_store","wheel_store")),
        "missing closure root")
    doc=dict(schema="gfx803.reviewed-overlay.v1",build_receipt_sha256=b.sha(a.build/"build-receipt.json"),
        overlay=str(overlay),wheel_store=r["wheel_store"],wheel_sha256=r["wheel_sha256"],
        hip_member_sha256=r["hip_member_sha256"],cpu_import=cpu,references=refs,closure=closure,
        gpu_executed=False,release_admitted=False,clean_client_restore_verified=False)
    b.write_new(a.output/"overlay.json",doc)
    print(json.dumps(doc,indent=2))

def verify_qualification(root,r,overlay):
    root=Path(root).resolve(strict=True)
    # Ordinary admitted-boot candidate runner, or the separately scoped
    # empirical readmission owner. Neither is a whole-stack release.
    if (root/"scope-result.json").is_file():
        from gfx803_topk_scoped_readmission import verify_scope_result
        p,rows=verify_scope_result(root,"reviewed")
        require(p["reviewed_build"]["overlay"]==str(overlay)
            and read(Path(p["reviewed_build"]["path"])/"build-receipt.json")==r
            and q.sha(Path(p["reviewed_build"]["path"])/"build-receipt.json")==p["reviewed_build"]["sha256"],
            "qualification build binding differs")
    else:
        p,rows=compare.read_arm(root,"candidate")
    require(set(rows)==set(CASES) and len(rows)==len(CASES),"all five eligible reviewed cases required")
    rt=p["runtime"]
    require(rt["wheel"]["sha256"]==r["wheel_sha256"]
        and rt["torch_hip"]["sha256"]==r["hip_member_sha256"]
        and Path(rt["torch_hip"]["path"]).resolve()==(overlay/"torch-site/torch/lib/libtorch_hip.so").resolve()
        and Path(rt["wheel"]["path"]).resolve()==Path(r["wheel_store"]).resolve()
        and Path(rt["hsa"]["path"]).resolve().is_relative_to(Path(r["rocm_store"]).resolve()),
        "qualified binary or runtime differs from reviewed overlay")
    return p,rows

def package(a):
    r=verify_build(a.build)
    o=read(a.overlay_receipt)
    require(o["schema"]=="gfx803.reviewed-overlay.v1"
        and o["build_receipt_sha256"]==b.sha(a.build/"build-receipt.json")
        and o["gpu_executed"] is False,"exact CPU overlay receipt required")
    overlay=verify_overlay(o["overlay"],r)
    p,rows=verify_qualification(a.qualification,r,overlay)
    a.output.mkdir(parents=True,exist_ok=False)
    doc=dict(schema="gfx803.reviewed-topk-delivery.v1",review_head=b.REVIEW,
        build_receipt_sha256=o["build_receipt_sha256"],overlay=str(overlay),
        wheel_store=r["wheel_store"],wheel_sha256=r["wheel_sha256"],
        hip_member_sha256=r["hip_member_sha256"],qualification_boot=p["boot_id"],
        qualified_cases=sorted(rows),withheld_cases=[0,1,4,5],
        scope="five-case reviewed candidate only",complete_schaka_benchmark=False,
        physical_retirement_certified=False,release_admitted=False,
        clean_client_restore_verified=False,cache_published=False)
    b.write_new(a.output/"delivery.json",doc)
    for src,name in ((a.build/"build-receipt.json","reviewed-build-receipt.json"),
        (a.overlay_receipt,"overlay-receipt.json"),(a.qualification/"observed.csv","patched.csv"),
        (a.qualification/"plan.json","qualification-plan.json"),
        (a.qualification/("scope-result.json" if (a.qualification/"scope-result.json").is_file()
                         else "accepted.json"),"qualification-result.json")):
        with (a.output/name).open("xb") as f:
            f.write(src.read_bytes());f.flush();os.fsync(f.fileno())
    if a.push:
        require(a.cache=="gfx803-rocm","explicit intended public candidate cache required")
        # Use normal authenticated Cachix CLI, not credentials in receipts.
        with (a.output/"cachix.log").open("xb") as f:
            subprocess.run(["cachix","push",a.cache,str(overlay),r["wheel_store"]],
                stdout=f,stderr=subprocess.STDOUT,check=True)
        b.write_new(a.output/"cache-publication.json",dict(doc,cache=a.cache,cache_published=True,
            push_log_sha256=b.sha(a.output/"cachix.log")))
    print(json.dumps(dict(doc,cache_published=bool(a.push)),indent=2))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sp=p.add_subparsers(dest="action",required=True)
    a=sp.add_parser("resolve");a.add_argument("--import-manifest",type=Path,required=True)
    a.add_argument("--base-ref",default=BASE+":10.1.0-full")
    a.add_argument("--mig-ref",default=MIG+":gfx803-rocm10.1")
    a.add_argument("--output",type=Path,required=True);a.set_defaults(fn=resolve)
    a=sp.add_parser("compose");a.add_argument("--build",type=Path,required=True)
    a.add_argument("--output",type=Path,required=True);a.set_defaults(fn=compose)
    a=sp.add_parser("package");a.add_argument("--build",type=Path,required=True)
    a.add_argument("--overlay-receipt",type=Path,required=True)
    a.add_argument("--qualification",type=Path,required=True)
    a.add_argument("--output",type=Path,required=True)
    a.add_argument("--push",action="store_true");a.add_argument("--cache",default="")
    a.set_defaults(fn=package)
    args=p.parse_args();args.fn(args)

if __name__=="__main__":main()
