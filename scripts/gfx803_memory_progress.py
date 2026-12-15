#!/usr/bin/env python3
"""Memory-progress precursor controls. CPU execution only; GPU matrix is declarative.

No HIP import, GPU access, reset, stress escalation or automatic GPU replay.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time

LANES={
 "host_copy":("cpu","host memory copy"),
 "resident_compute":("gpu","resident compute; validation readback separate"),
 "tensor_switch":("gpu","reduced historical convolution switch; exact FP32 CPU reference"),
 "historical_switch":("gpu","original convolution dimensions"),
 "gemm_copy_chain":("gpu","dependent GEMM and host transfers"),
 "h2d":("gpu","host to device"),
 "d2h":("gpu","device to host"),
 "d2d":("gpu","device to device"),
 "sdma_compare":("gpu","copy engine route must be independently observed"),
 "blocking_compare":("gpu","blocking versus async, same bytes and dependency"),
 "allocation_compare":("gpu","stable versus fresh backing"),
 "pinning_compare":("gpu","pageable versus pinned backing"),
}
STAGES=("allocated","submitted","completed","verified")
def payload_receipt(expected, observed):
    """Independent CPU byte oracle; synchronization is not integrity."""
    if not isinstance(expected,bytes) or not isinstance(observed,bytes):
        raise TypeError("byte payloads required")
    first=next((i for i,(a,b) in enumerate(zip(expected,observed)) if a!=b),None)
    if first is None and len(expected)!=len(observed):first=min(len(expected),len(observed))
    return dict(ok=expected==observed,sha256=hashlib.sha256(observed).hexdigest(),
        expected_sha256=hashlib.sha256(expected).hexdigest(),expected_bytes=len(expected),
        observed_bytes=len(observed),first_mismatch=first,
        expected_byte=expected[first] if first is not None and first<len(expected) else None,
        observed_byte=observed[first] if first is not None and first<len(observed) else None)

def comparison_plan():
    """Declarative; each arm requires explicit independent hardware arming."""
    base=dict(size=4096,iterations=3,pinned=False,renew=False,nonblocking=False)
    arms={lane+"_base":dict(base,lane=lane) for lane in
          ("resident_compute","h2d","d2h","d2d","tensor_switch")}
    arms["historical_switch_base"]=dict(base,lane="historical_switch",iterations=5)
    arms["gemm_copy_chain_base"]=dict(base,lane="gemm_copy_chain",iterations=6)
    arms["gemm_copy_chain_pinned"]=dict(arms["gemm_copy_chain_base"],pinned=True)
    arms["gemm_copy_chain_nonblocking"]=dict(arms["gemm_copy_chain_base"],nonblocking=True)
    pairs=[]
    for lane in ("h2d","d2h","d2d"):
        for factor in ("renew","nonblocking")+(("pinned",) if lane!="d2d" else ()):
            name=lane+"_"+factor
            arms[name]=dict(arms[lane+"_base"],**{factor:True})
            pairs.append(dict(reference=lane+"_base",variant=name,factor=factor))
    return dict(arms=arms,pairs=pairs,auto_execute=False,case4="frozen",
                runtime_control="same pinned manifest per pair",
                limitations=["renewal is allocator-level, not physical reuse",
                    "nonblocking is API request, not observed overlap",
                    "pinning does not prove SVM activation",
                    "reduced tensor switch does not identify solver"])

def plan():
    return {k:dict(backend=v[0],question=v[1],executable=v[0]=="cpu",
        stages=STAGES,engine_attribution="unobserved" if v[0]=="gpu" else "not_applicable")
        for k,v in LANES.items()}

def run_cpu(path,size=65536,iterations=16,renew=False):
    if type(size) is not int or not 1<=size<=1048576:
        raise ValueError("size outside bounded CPU control")
    if type(iterations) is not int or not 1<=iterations<=64:
        raise ValueError("iteration cap")
    boot=Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    run=os.urandom(12).hex()
    with path.open("x") as fp:
        def emit(i,stage,**kw):
            fp.write(json.dumps(dict(boot_id=boot,run_id=run,backend="cpu",
                lane="host_copy",operation=i,stage=stage,monotonic_ns=time.monotonic_ns(),**kw))+"\n")
            fp.flush()
        src=bytearray(size);dst=bytearray(size)
        for i in range(iterations):
            if renew:src=bytearray(size);dst=bytearray(size)
            src[:]=bytes([i%251])*size
            emit(i,"allocated",bytes=size,renew=renew)
            emit(i,"submitted")
            dst[:]=src
            emit(i,"completed")
            ok=src==dst
            emit(i,"verified",**payload_receipt(bytes(src),bytes(dst)))
            if not ok:break
        os.fsync(fp.fileno())

def analyse(rows):
    groups={};warnings=[]
    for n,e in enumerate(rows,1):
        keys=("boot_id","run_id","backend","lane","operation")
        if e.get("stage") not in STAGES:continue
        if any(k not in e for k in keys) or not all(isinstance(e[k],str) and e[k] for k in keys[:-1]) or type(e["operation"]) is not int:
            warnings.append(n);continue
        key=tuple(e[k] for k in keys)
        groups.setdefault(key,[]).append(e)
    result=[]
    for key,events in groups.items():
        stages=[x.get("stage") for x in events]
        stamps=[x.get("monotonic_ns") for x in events]
        valid=(stages==list(STAGES[:len(stages)]) and all(type(t) is int and t>=0 for t in stamps)
               and all(a<=b for a,b in zip(stamps,stamps[1:])))
        status="invalid_sequence"
        if valid:
            status="incomplete_observation"
            if len(stages)==4:
                status="verified" if events[-1].get("ok") is True else "verification_failed"
        result.append(dict(scope=key,status=status,
            submit_to_complete_ns=stamps[2]-stamps[1] if valid and len(stages)>=3 else None))
    return dict(operations=result,malformed_lines=warnings,root_cause="unresolved",
                note="Incomplete observation is not proof of hardware stall; CPU success does not qualify GPU.")

GPU_STAGES=("setup_begin","allocated","submitted","api_return","completed","verify_begin","verified")
def audit_gpu(rows):
    """Strict schema2, one run. Missing evidence is not hardware failure."""
    def report(status,**kw):
        return dict(status=status,root_cause="unresolved",hardware_completion="unobserved",
                    physical_backing="unobserved",engine_route="unobserved",**kw)
    if not rows or any(not isinstance(e,dict) for e in rows):
        return report("invalid_receipt")
    pre=rows[0]
    if pre.get("stage")!="preflight" or pre.get("schema")!=2:
        return report("invalid_receipt")
    stamps=[e.get("monotonic_ns") for e in rows]
    if any(type(x) is not int or x<0 for x in stamps) or any(a>b for a,b in zip(stamps,stamps[1:])):
        return report("invalid_receipt")
    if len(rows)==1:return report("incomplete_observation",next_stage="runtime")
    runtime=rows[1]
    keys=("boot_id","run_id","backend","lane")
    if (runtime.get("stage")!="runtime" or runtime.get("schema")!=2 or
        runtime.get("backend")!="hip" or any(not isinstance(runtime.get(k),str) or not runtime[k] for k in keys)
        or any(runtime.get(k)!=pre.get(k) for k in ("boot_id","lane","iterations","pid"))):
        return report("invalid_receipt")
    count=runtime.get("iterations")
    if type(count) is not int or not 1<=count<=8:return report("invalid_receipt")
    pos=2
    def scoped(e):return all(e.get(k)==runtime[k] for k in keys)
    def hash_valid(x):return isinstance(x,str) and len(x)==64 and all(c in "0123456789abcdef" for c in x)
    for i in range(count):
        expected_hash=None
        for stage in GPU_STAGES:
            if pos==len(rows):return report("incomplete_observation",operation=i,next_stage=stage)
            e=rows[pos];pos+=1
            if not scoped(e) or type(e.get("operation")) is not int or e["operation"]!=i or e.get("stage")!=stage:
                return report("invalid_receipt",operation=i,next_stage=stage)
            if stage=="allocated":expected_hash=e.get("expected_sha256")
            if stage=="verified":
                h=e.get("sha256");ok=e.get("ok")
                if not all(hash_valid(x) for x in (h,expected_hash,e.get("expected_sha256"))):
                    return report("invalid_receipt",operation=i)
                if (type(ok) is not bool or e.get("expected_sha256")!=expected_hash or
                    ok!=(h==expected_hash) or (ok and e.get("first_mismatch") is not None) or
                    (not ok and type(e.get("first_mismatch")) is not int)):
                    return report("invalid_receipt",operation=i)
                if not ok:
                    tail=rows[pos:]
                    if tail and (len(tail)!=1 or tail[0].get("stage")!="run_end" or tail[0].get("ok") is not False or
                        tail[0].get("first_failed_operation")!=i or not scoped(tail[0])):
                        return report("invalid_receipt",operation=i)
                    return report("payload_divergence",operation=i,first_mismatch=e["first_mismatch"],
                        expected_byte=e.get("expected_byte"),observed_byte=e.get("observed_byte"),
                        tensor_role=e.get("tensor_role"),
                        host_completion="synchronize_returned",footer_present=bool(tail))
    tail=rows[pos:]
    if not tail:return report("incomplete_observation",next_stage="run_end")
    if len(tail)!=1 or tail[0].get("stage")!="run_end" or tail[0].get("ok") is not True or not scoped(tail[0]):
        return report("invalid_receipt")
    return report("payloads_verified",operations=count,host_completion="synchronize_returned")


def compare_gpu(reference, variant, reference_arm, variant_arm):
    """One-factor comparison of already captured receipts. Never launches HIP."""
    from gfx803_memory_runtime import FAMILIES
    plan=comparison_plan()
    pair=next((p for p in plan["pairs"] if p["reference"]==reference_arm and p["variant"]==variant_arm),None)
    def result(status,**kw):
        return dict(status=status,root_cause="unresolved",**kw)
    if pair is None:return result("ineligible",reason="unknown_pair")
    audits=[audit_gpu(x) for x in (reference,variant)]
    if any(a["status"] not in ("payloads_verified","payload_divergence") for a in audits):
        return result("ineligible",reason="incomplete_or_invalid_receipt",audits=audits)
    runtimes=[x[1] for x in (reference,variant)]
    for rows,run,arm in zip((reference,variant),runtimes,(reference_arm,variant_arm)):
        conf=dict(plan["arms"][arm])
        conf["bytes"]=conf.pop("size")
        if any(type(run.get(k)) is not type(val) or run[k]!=val for k,val in conf.items()):
            return result("ineligible",reason="arm_configuration_mismatch")
        # Pair arms are transfer probes with deterministic full-size payloads.
        for e in rows[2:]:
            stage=e.get("stage")
            if stage not in ("allocated","verified"):continue
            i=e["operation"]
            expected=bytes((j%241+i)%241 for j in range(conf["bytes"]))
            if e.get("expected_sha256")!=hashlib.sha256(expected).hexdigest():
                return result("ineligible",reason="incorrect_expected_payload")
            if stage=="allocated" and e.get("bytes")!=conf["bytes"]:
                return result("ineligible",reason="incorrect_payload_size")
            if stage=="verified" and (e.get("expected_bytes")!=conf["bytes"] or
                e.get("observed_bytes")!=conf["bytes"]):
                return result("ineligible",reason="incorrect_payload_size")
        device=run.get("device_identity")
        manifest=rows[0].get("runtime_manifest")
        observed=run.get("runtime_identity")
        if (not isinstance(device,dict) or not device.get("bdf") or device.get("boot_vga") not in ("0","1") or
            (device.get("boot_vga")=="1" and rows[0].get("display_risk_accepted") is not True) or
            device!=rows[0].get("device_identity") or not isinstance(manifest,dict) or
            not isinstance(observed,dict) or set(manifest)!=set(FAMILIES) or set(observed)!=set(FAMILIES)):
            return result("ineligible",reason="missing_device_or_runtime_provenance")
        for k in FAMILIES:
            h=manifest[k]
            if (not isinstance(h,str) or len(h)!=64 or any(c not in "0123456789abcdef" for c in h)
                or not isinstance(observed[k],dict) or observed[k].get("sha256")!=h):
                return result("ineligible",reason="runtime_hash_mismatch")
        if not isinstance(run.get("environment"),dict) or any(not run.get(k) for k in ("kernel","arch","torch","hip")):
            return result("ineligible",reason="missing_environment")
    a,b=runtimes
    if a["run_id"]==b["run_id"]:return result("ineligible",reason="same_run")
    for k in ("boot_id","device_identity","kernel","arch","torch","hip","environment"):
        if a[k]!=b[k]:return result("ineligible",reason="unmatched_"+k)
    if reference[0]["runtime_manifest"]!=variant[0]["runtime_manifest"]:
        return result("ineligible",reason="unmatched_runtime")
    expected=[{e["operation"]:e["expected_sha256"] for e in rows if e.get("stage")=="allocated"} for rows in (reference,variant)]
    shared=set(expected[0])&set(expected[1])
    if not shared or any(expected[0][i]!=expected[1][i] for i in shared):
        return result("ineligible",reason="unmatched_payload")
    return result("matched_observation",factor=pair["factor"],reference=audits[0],variant=audits[1],
                  shared_operations=sorted(shared),note="One pair is not causal proof; no automatic next arm.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--cpu",action="store_true")
    p.add_argument("--audit-gpu",type=Path)
    p.add_argument("--comparisons",action="store_true")
    p.add_argument("--compare-gpu",nargs=4,metavar=("BASE_ARM","BASE_JSONL","VARIANT_ARM","VARIANT_JSONL"))
    p.add_argument("--size",type=int,default=65536)
    p.add_argument("--iterations",type=int,default=16)
    p.add_argument("--renew",action="store_true")
    a=p.parse_args()
    if a.compare_gpu:
        if a.cpu or a.audit_gpu or a.comparisons:p.error("choose one mode")
        base,bpath,var,vpath=a.compare_gpu
        try:
            rows=[[json.loads(line) for line in Path(path).read_text().splitlines()] for path in (bpath,vpath)]
            report=compare_gpu(*rows,base,var)
        except (ValueError,OSError):report=dict(status="ineligible",reason="unreadable_receipt")
        with a.output.open("x") as fp:json.dump(report,fp,indent=2)
    elif a.comparisons:
        if a.cpu or a.audit_gpu:p.error("choose one mode")
        with a.output.open("x") as fp:json.dump(comparison_plan(),fp,indent=2)
    elif a.audit_gpu:
        if a.cpu:p.error("choose one mode")
        try:rows=[json.loads(line) for line in a.audit_gpu.read_text().splitlines()]
        except (ValueError,OSError):rows=[]
        with a.output.open("x") as fp:json.dump(audit_gpu(rows),fp,indent=2)
    elif a.cpu:
        run_cpu(a.output,a.size,a.iterations,a.renew)
    else:
        with a.output.open("x") as fp:json.dump(plan(),fp,indent=2)
if __name__=="__main__":main()
