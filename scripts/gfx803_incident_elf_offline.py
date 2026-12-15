#!/usr/bin/env python3
"""Read-only incident ELF and retained observation audit. No device execution."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from gfx803_ccob_member_index import index
from gfx803_ccob_all_members_topk import run, TARGET
from gfx803_amdgpu_msgpack_notes import notes, kernels_from_notes
from gfx803_mbtopk_elf_attribution import sha256, parse_sections

SHA="c1ad552aac76766b14ad78b993b5e3ee7a3b72c7fc48b7d72345516cf6fba7ff"
BUILD="3d27b29d191725660bbc4b8a83cb2f4753a09921"
PAT=re.compile(r"radix_sort_onesweep|fill_index_and_segment|sort_postprocess|TensorTopK|mbtopk|sbtopk|warptopk|gatherTopK|__hipRegister(?:Function|FatBinary|Var)",re.I)
# Include both the mode and profiler identity.  They are the material known
# difference between the baseline and ROCprof observations; omitting them
# would make a successful-run comparison misleadingly look identical.
FIELDS=("kernel_release","python_sha256","benchmark_sha256","child_sha256",
        "environment_redacted","original_overlay","mode","rocprofiler")
MAX=1024**3

def identity(path):
    if sha256(path)!=SHA: raise ValueError("wrong incident ELF SHA")
    s=subprocess.check_output(["readelf","-n",str(path)],text=True,timeout=90)
    if set(re.findall(r"Build ID:\s*([0-9a-fA-F]+)",s))!={BUILD}:
        raise ValueError("wrong incident Build ID")
    return {"sha256":SHA,"build_id":BUILD,"path":str(path)}

def scan(path,flag):
    with tempfile.TemporaryFile() as out:
        subprocess.run(["readelf","-W",flag,str(path)],stdout=out,stderr=subprocess.DEVNULL,check=True,timeout=90)
        out.seek(0)
        rows=[]
        for line in out:
            s=line.decode(errors="replace").rstrip()
            if PAT.search(s):
                rows.append(s)
                if len(rows)>100000: raise ValueError("symbol cap exceeded")
        return rows

def diff(a,b,keys):
    return {k:{"left":a.get(k),"right":b.get(k),"status":
        "unknown" if k not in a or k not in b or a[k] is None or b[k] is None
        else "equal" if a[k]==b[k] else "different"} for k in keys}

def retained(summary,folder):
    result={}
    for key,name in (("preflight_json","preflight.json"),("child_events_jsonl","child-events.jsonl"),
                     ("supervisor_result_json","supervisor-result.json"),("host_heartbeat_jsonl","host-heartbeat.jsonl")):
        p=folder/name
        expected=summary["artifact_hashes"].get(key)
        if expected is None or not p.is_file():
            result[key]={"status":"unknown"}
        else:
            actual=sha256(p)
            if actual!=expected: raise ValueError("retained artifact hash mismatch: "+str(p))
            result[key]={"status":"verified","sha256":actual}
    pre={}
    if result["preflight_json"]["status"]=="verified":
        pre=json.loads((folder/"preflight.json").read_text())["preflight"]
    return result,pre

def summarize(data):
    entries=notes(data)
    kernels=kernels_from_notes(entries)
    if not kernels or any(e.get("decode_error") for e in entries):
        raise ValueError("metadata incomplete or absent")
    return {"sha256":hashlib.sha256(data).hexdigest(),"kernel_count":len(kernels),
            "matches":[k for k in kernels if PAT.search(k["name"])]}

def inventory(raw,bundler,checkpoint):
    ix=index(raw)
    if not ix["members"]: raise ValueError("no CCOB members; unsupported container")
    report={"index":ix,"members":[],"complete":False}
    with tempfile.TemporaryDirectory() as td:
        m=Path(td)/"member.ccob"; o=Path(td)/"device.o"
        for e in ix["members"]:
            m.write_bytes(raw[e["offset"]:e["offset"]+e["compressed_member_bytes"]])
            o.unlink(missing_ok=True)
            row={"index":e["index"],"member_sha256":e["sha256"]}
            listing=run([str(bundler),"--type=o",f"--input={m}","--list"])
            targets=listing.get("stdout","").splitlines()
            row["targets"]=targets
            if listing["exit"]!=0: row["status"]="list-error"
            elif TARGET not in targets: row["status"]="target-not-listed"
            else:
                res=run([str(bundler),"--type=o",f"--input={m}",f"--targets={TARGET}",f"--output={o}","--unbundle"])
                if res["exit"]!=0 or not o.is_file() or o.stat().st_size>128*1024**2:
                    row["status"]="unbundle-error"
                else:
                    try: row.update(summarize(o.read_bytes())); row["status"]="decoded"
                    except ValueError as ex: row.update(status="metadata-unknown",error=str(ex))
            report["members"].append(row)
            checkpoint(report)
    report["complete"]=all(r["status"] in ("decoded","target-not-listed") for r in report["members"])
    checkpoint(report)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--elf",type=Path,required=True)
    p.add_argument("--bundler",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--baseline-dir",type=Path,required=True)
    p.add_argument("--profile-dir",type=Path,required=True)
    a=p.parse_args()
    if not a.bundler.is_absolute() or not a.bundler.is_file(): p.error("exact bundler path required")
    ident=identity(a.elf)
    root=Path(__file__).resolve().parents[1]/"docs/receipts"
    b=json.loads((root/"gfx803_case4_baseline_observation_20261129.json").read_text())
    pdoc=json.loads((root/"gfx803_case4_rocprof_instrumented_20261129.json").read_text())
    for doc in (b,pdoc):
        if doc["runtime"]["libtorch_hip_sha256"]!=SHA or doc["runtime"]["libtorch_hip_build_id"]!=BUILD:
            raise ValueError("observation identity mismatch")
    if b["case"]!=pdoc["case"]: raise ValueError("case mismatch")
    ba,bp=retained(b,a.baseline_dir); pa,pp=retained(pdoc,a.profile_dir)
    a.out.mkdir(parents=True,exist_ok=False)
    def save(name,data):
        dest=a.out/name; tmp=dest.with_suffix(".tmp")
        tmp.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n"); os.replace(tmp,dest)
    save("comparison.json",dict(identity=ident,baseline_artifacts=ba,profile_artifacts=pa,
        successful_run_delta=diff(bp,pp,FIELDS),historical_environment_delta="unknown: original comparable preflight unavailable",
        historical_dispatch=None,first_failing_return=None,recovery_proven=False))
    syms=scan(a.elf,"-s"); rels=scan(a.elf,"-r")
    save("host.json",dict(identity=ident,symbols=syms,relocations=rels,registration_call_mapping_proven=False))
    sections=parse_sections(subprocess.check_output(["readelf","-WS",str(a.elf)],text=True,timeout=90))
    selected=[s for s in sections if s["name"]==".hip_fatbin"]
    if len(selected)!=1: raise ValueError("expected unique hip fatbin")
    sec=selected[0]
    if not 0<sec["size_bytes"]<=MAX: raise ValueError("invalid fatbin size")
    with a.elf.open("rb") as f:
        f.seek(sec["file_offset"]); raw=f.read(sec["size_bytes"])
    if len(raw)!=sec["size_bytes"]: raise ValueError("truncated fatbin")
    result=inventory(raw,a.bundler,lambda x:save("device.json",dict(identity=ident,**x)))
    print(json.dumps({"members":len(result["members"]),"complete":result["complete"],"gpu_runs":0}))
    return 0 if result["complete"] else 2
if __name__=="__main__":
    raise SystemExit(main())
