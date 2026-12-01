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
 "h2d":("gpu","host to device"),
 "d2h":("gpu","device to host"),
 "d2d":("gpu","device to device"),
 "sdma_compare":("gpu","copy engine route must be independently observed"),
 "blocking_compare":("gpu","blocking versus async, same bytes and dependency"),
 "allocation_compare":("gpu","stable versus fresh backing"),
 "pinning_compare":("gpu","pageable versus pinned backing"),
}
STAGES=("allocated","submitted","completed","verified")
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
            emit(i,"verified",ok=ok,sha256=hashlib.sha256(dst).hexdigest())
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

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--cpu",action="store_true")
    p.add_argument("--size",type=int,default=65536)
    p.add_argument("--iterations",type=int,default=16)
    p.add_argument("--renew",action="store_true")
    a=p.parse_args()
    if a.cpu:
        run_cpu(a.output,a.size,a.iterations,a.renew)
    else:
        with a.output.open("x") as fp:json.dump(plan(),fp,indent=2)
if __name__=="__main__":main()
