#!/usr/bin/env python3
"""Explicitly armed small single-lane HIP diagnostic, not a crash reproducer.

No pressure escalation, concurrent workload, reset, driver change or case4.
Only independent recoverable hardware; user attestation is not detection.
The API route does not establish SDMA engine identity.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from gfx803_memory_runtime import mapped_identity,verify_expected,FAMILIES
from gfx803_memory_progress import payload_receipt

LANES=("resident_compute","h2d","d2h","d2d")
ACK="INDEPENDENT RECOVERABLE GPU"
def validate(lane,size,iterations,pinned,renew):
    if lane not in LANES or type(size) is not int or not 256<=size<=65536:
        raise ValueError("single small lane only")
    if type(iterations) is not int or not 1<=iterations<=8:
        raise ValueError("iteration cap")
    if pinned and lane not in ("h2d","d2h"):
        raise ValueError("pinning only for host transfer")
    if renew and lane=="resident_compute":
        raise ValueError("resident compute requires stable buffers")

def run(torch,fp,lane,size,iterations,pinned=False,renew=False,nonblocking=False,expected_hashes=None):
    validate(lane,size,iterations,pinned,renew)
    props=torch.cuda.get_device_properties(0)
    arch=str(getattr(props,"gcnArchName",getattr(props,"gcn_arch_name","")))
    if not torch.version.hip or arch.split(":")[0]!="gfx803":
        raise ValueError("actual HIP gfx803 required")
    boot=Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    rid=os.urandom(12).hex()
    def emit(stage,i=-1,**kw):
        fp.write(json.dumps(dict(stage=stage,operation=i,boot_id=boot,run_id=rid,
            lane=lane,backend="hip",monotonic_ns=time.monotonic_ns(),**kw))+"\n")
        fp.flush()
        os.fsync(fp.fileno())
    if expected_hashes is None:raise ValueError("expected runtime hashes required")
    identity=mapped_identity(Path("/proc/self/maps").read_text().splitlines())
    verify_expected(identity,expected_hashes)
    emit("runtime",schema=2,iterations=iterations,runtime_identity=identity,arch=arch,torch=str(torch.__version__),hip=str(torch.version.hip),
         kernel=os.uname().release,pid=os.getpid(),bytes=size,pinned=pinned,renew=renew,
         nonblocking=nonblocking,engine_attribution="unobserved",
         environment={k:os.environ.get(k) for k in ("HSA_ENABLE_SDMA","HIP_LAUNCH_BLOCKING","HSA_OVERRIDE_GFX_VERSION","ROCR_VISIBLE_DEVICES","HIP_VISIBLE_DEVICES")},
         mapped_libraries=sorted({line.split()[-1] for line in Path("/proc/self/maps").read_text().splitlines()
            if any(k in line for k in ("libamdhip64.so","libhsa-runtime64.so","libtorch_hip.so"))}))
    with torch.no_grad():
        a=b=host=out=None
        for i in range(iterations):
            emit("setup_begin",i)
            if i==0 or renew:
                host=torch.empty(size,dtype=torch.uint8,device="cpu",pin_memory=pinned)
                out=torch.empty_like(host,pin_memory=pinned)
                a=torch.empty(size,dtype=torch.uint8,device="cuda")
                b=torch.empty_like(a)
            # Resident chain consumes previous device output; upload only once.
            if lane!="resident_compute" or i==0:
                expected=((torch.arange(size,dtype=torch.int64)%241+i)%241).to(torch.uint8)
                host.copy_(expected)
                if lane!="h2d":a.copy_(host,non_blocking=False)
            if lane=="resident_compute":expected=(expected+1).to(torch.uint8)
            target=a if lane=="h2d" else out if lane=="d2h" else b
            target.fill_(255)
            torch.cuda.synchronize()
            emit("allocated",i,bytes=size,allocation_epoch=i if renew else 0,
                 expected_sha256=hashlib.sha256(expected.numpy().tobytes()).hexdigest(),
                 device_pointer=int(target.data_ptr()) if lane!="d2h" else None,
                 backing_identity="unobserved")
            emit("submitted",i)
            if lane=="h2d":a.copy_(host,non_blocking=nonblocking)
            elif lane=="d2h":out.copy_(a,non_blocking=nonblocking)
            elif lane=="d2d":b.copy_(a,non_blocking=nonblocking)
            else:torch.add(a,1,out=b)
            emit("api_return",i)
            torch.cuda.synchronize()
            emit("completed",i,completion="host_synchronize_return")
            emit("verify_begin",i)
            if lane!="d2h":
                out.copy_(a if lane=="h2d" else b,non_blocking=False)
                torch.cuda.synchronize()
            receipt=payload_receipt(expected.numpy().tobytes(),out.numpy().tobytes())
            emit("verified",i,**receipt)
            if not receipt["ok"]:
                emit("run_end",ok=False,first_failed_operation=i)
                return False
            if lane=="resident_compute":a,b=b,a
    emit("run_end",ok=True)
    return True

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lane",choices=LANES,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--size",type=int,default=4096)
    p.add_argument("--iterations",type=int,default=2)
    for flag in ("pinned","renew","nonblocking","arm"):
        p.add_argument("--"+flag,action="store_true")
    p.add_argument("--runtime-manifest",type=Path)
    a=p.parse_args()
    validate(a.lane,a.size,a.iterations,a.pinned,a.renew)
    if not a.arm:
        print("Plan only; no HIP initialized.")
        return 0
    if not sys.stdin.isatty() or input("Independent recoverable hardware only. Type "+ACK+": ")!=ACK:
        print("Disarmed.")
        return 2
    if a.runtime_manifest is None:p.error("runtime manifest required")
    expected=json.loads(a.runtime_manifest.read_text())
    if set(expected)!=set(FAMILIES) or any(not isinstance(v,str) or len(v)!=64 or any(c not in "0123456789abcdef" for c in v) for v in expected.values()):
        p.error("manifest requires three lowercase SHA256 hashes")
    with a.output.open("x") as fp:
        fp.write(json.dumps(dict(stage="preflight",schema=2,lane=a.lane,iterations=a.iterations,
            boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            monotonic_ns=time.monotonic_ns(),pid=os.getpid(),runtime_manifest=expected))+"\n")
        fp.flush();os.fsync(fp.fileno())
        import torch
        return 0 if run(torch,fp,a.lane,a.size,a.iterations,a.pinned,a.renew,a.nonblocking,expected) else 1
if __name__=="__main__":sys.exit(main())
