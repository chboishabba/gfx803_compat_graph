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
from gfx803_memory_runtime import mapped_identity,verify_expected,FAMILIES,pci_identity,hip_pci_identity
from gfx803_memory_progress import payload_receipt

LANES=("resident_compute","h2d","d2h","d2d","tensor_switch","historical_switch","gemm_copy_chain")
ACK="INDEPENDENT RECOVERABLE GPU"
DISPLAY_ACK="I ACCEPT DISPLAY GPU WEDGE AND REBOOT RISK"
def validate(lane,size,iterations,pinned,renew,nonblocking=False):
    if lane not in LANES or type(size) is not int or not 256<=size<=65536:
        raise ValueError("single small lane only")
    if type(iterations) is not int or not 1<=iterations<=8:
        raise ValueError("iteration cap")
    if pinned and lane not in ("h2d","d2h","gemm_copy_chain"):
        raise ValueError("pinning only for host transfer")
    if lane=="tensor_switch" and (size!=4096 or iterations!=3 or pinned or renew or nonblocking):
        raise ValueError("tensor switch requires fixed plan and three synchronous operations")
    if lane=="historical_switch" and (size!=4096 or iterations!=5 or pinned or renew or nonblocking):
        raise ValueError("historical switch requires fixed five-operation plan")
    if lane=="gemm_copy_chain" and (size!=4096 or iterations!=6 or renew):
        raise ValueError("GEMM copy chain uses fixed six-operation plan")
    if renew and lane=="resident_compute":
        raise ValueError("resident compute requires stable buffers")

def run(torch,fp,lane,size,iterations,pinned=False,renew=False,nonblocking=False,expected_hashes=None,expected_device=None):
    validate(lane,size,iterations,pinned,renew,nonblocking)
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
    device=hip_pci_identity(identity,expected_device)
    emit("runtime",schema=2,iterations=iterations,device_identity=device,runtime_identity=identity,arch=arch,torch=str(torch.__version__),hip=str(torch.version.hip),
         kernel=os.uname().release,pid=os.getpid(),bytes=size,pinned=pinned,renew=renew,
         nonblocking=nonblocking,engine_attribution="unobserved",
         environment={k:os.environ.get(k) for k in ("HSA_ENABLE_SDMA","HIP_LAUNCH_BLOCKING","HSA_OVERRIDE_GFX_VERSION","ROCR_VISIBLE_DEVICES","HIP_VISIBLE_DEVICES","CUDA_VISIBLE_DEVICES","ROC_ENABLE_PRE_VEGA","LD_PRELOAD","LD_LIBRARY_PATH","MIOPEN_DEBUG_CONV_WINOGRAD","MIOPEN_DEBUG_CONV_FFT","MIOPEN_FIND_MODE","MIOPEN_USER_DB_PATH","MIOPEN_CUSTOM_CACHE_DIR")},
         mapped_libraries=sorted({line.split()[-1] for line in Path("/proc/self/maps").read_text().splitlines()
            if any(k in line for k in ("libamdhip64.so","libhsa-runtime64.so","libtorch_hip.so"))}))
    if lane=="tensor_switch":
        return run_tensor_switch(torch,emit)
    if lane=="historical_switch":
        return run_historical_switch(torch,emit)
    if lane=="gemm_copy_chain":
        return run_gemm_copy_chain(torch,emit,pinned,nonblocking)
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

def run_tensor_switch(torch,emit):
    """Reduced historical monitor -> transpose-conv -> monitor sequence.
    Integer-valued FP32 operands give an exact CPU arithmetic oracle.
    """
    F=torch.nn.functional
    with torch.no_grad():
        mx0=(torch.arange(512,dtype=torch.int64)%7-3).float().reshape(1,8,8,8)
        mw0=(torch.arange(64,dtype=torch.int64)%5-2).float().reshape(8,8,1,1)
        tx0=(torch.arange(128,dtype=torch.int64)%7-3).float().reshape(1,8,4,4)
        tw0=(torch.arange(1024,dtype=torch.int64)%5-2).float().reshape(8,8,4,4)
        refs=(F.conv2d(mx0,mw0),F.conv_transpose2d(tx0,tw0,stride=2,padding=1))
        for i,label in enumerate(("monitor_before","transpose_trigger","monitor_after")):
            emit("setup_begin",i,tensor_role=label)
            if i==0:mx,mw=mx0.cuda(),mw0.cuda()
            if i==1:tx,tw=tx0.cuda(),tw0.cuda()
            ref=refs[1 if i==1 else 0].contiguous()
            ref[ref==0]=0.0
            expected=ref.numpy().tobytes()
            torch.cuda.synchronize()
            emit("allocated",i,bytes=len(expected),allocation_epoch=0,
                 expected_sha256=hashlib.sha256(expected).hexdigest(),
                 tensor_role=label,backing_identity="unobserved")
            emit("submitted",i)
            result=F.conv_transpose2d(tx,tw,stride=2,padding=1) if i==1 else F.conv2d(mx,mw)
            emit("api_return",i)
            torch.cuda.synchronize()
            emit("completed",i,completion="host_synchronize_return")
            emit("verify_begin",i)
            actual=result.cpu().contiguous()
            torch.cuda.synchronize()
            # Normalize signed zero; its sign is not a numerical divergence.
            actual[actual==0]=0.0
            receipt=payload_receipt(expected,actual.numpy().tobytes())
            receipt["tensor_role"]=label
            receipt["first_mismatch_element"]=None if receipt["first_mismatch"] is None else receipt["first_mismatch"]//4
            emit("verified",i,**receipt)
            if not receipt["ok"]:
                emit("run_end",ok=False,first_failed_operation=i)
                return False
    emit("run_end",ok=True)
    return True

# Original check_switch_corruption.py dimensions and sequence, not original RNG.
HISTORICAL_SWITCH=(
    ("monitor_before",(1,128,16,16),(128,128,1,1),1,0,False),
    ("conv_64_64",(1,64,32,32),(64,64,3,3),1,1,False),
    ("conv_64_128",(1,64,32,32),(128,64,3,3),2,1,False),
    ("transpose_256_128",(1,256,8,8),(256,128,4,4),2,1,True),
    ("monitor_after",(1,128,16,16),(128,128,1,1),1,0,False),
)

def run_historical_switch(torch,emit):
    """Original dimensions; exact small-integer FP32 oracle, one switch cycle."""
    import math
    F=torch.nn.functional
    monitor=None
    with torch.no_grad():
        for i,(label,xshape,wshape,stride,pad,transpose) in enumerate(HISTORICAL_SWITCH):
            emit("setup_begin",i,tensor_role=label,input_shape=xshape,weight_shape=wshape)
            if i==4:
                x,w,gx,gw=monitor
            else:
                x=((torch.arange(math.prod(xshape),dtype=torch.int64)%7)-3).float().reshape(xshape)
                w=((torch.arange(math.prod(wshape),dtype=torch.int64)%5)-2).float().reshape(wshape)
                gx,gw=x.cuda(),w.cuda()
                if i==0:monitor=(x,w,gx,gw)
            conv=F.conv_transpose2d if transpose else F.conv2d
            ref=conv(x,w,stride=stride,padding=pad).contiguous()
            ref[ref==0]=0.0
            expected=ref.numpy().tobytes()
            torch.cuda.synchronize()
            emit("allocated",i,bytes=len(expected),expected_sha256=hashlib.sha256(expected).hexdigest(),
                 tensor_role=label,allocation_epoch=0,backing_identity="unobserved")
            emit("submitted",i)
            y=conv(gx,gw,stride=stride,padding=pad)
            emit("api_return",i)
            torch.cuda.synchronize()
            emit("completed",i,completion="host_synchronize_return")
            emit("verify_begin",i)
            actual=y.cpu().contiguous()
            torch.cuda.synchronize()
            actual[actual==0]=0.0
            receipt=payload_receipt(expected,actual.numpy().tobytes())
            emit("verified",i,tensor_role=label,**receipt)
            if not receipt["ok"]:
                emit("run_end",ok=False,first_failed_operation=i)
                return False
    emit("run_end",ok=True)
    return True

def run_gemm_copy_chain(torch,emit,pinned,nonblocking):
    """WhisperX-inspired dependent GEMM/D2H/H2D chain, not WhisperX replay."""
    with torch.no_grad():
        x=(torch.arange(1024,dtype=torch.int64)%7-3).float().reshape(32,32)
        w=torch.eye(32,dtype=torch.float32)*2
        gx,gw=x.cuda(),w.cuda()
        host=torch.empty_like(x,pin_memory=pinned)
        dst=torch.empty_like(gx)
        expected=x
        for i,role in enumerate(("gemm","d2h","h2d","gemm","d2h","h2d")):
            emit("setup_begin",i,tensor_role=role)
            if role=="gemm":
                expected=expected*2
            elif role=="d2h":
                host.fill_(float("nan"))
            else:
                dst.fill_(float("nan"))
            torch.cuda.synchronize()
            expected_bytes=expected.contiguous().numpy().tobytes()
            emit("allocated",i,bytes=len(expected_bytes),expected_sha256=hashlib.sha256(expected_bytes).hexdigest(),
                 tensor_role=role,allocation_epoch=0,backing_identity="unobserved")
            emit("submitted",i)
            if role=="gemm":gx=torch.mm(gx,gw)
            elif role=="d2h":host.copy_(gx,non_blocking=nonblocking)
            else:dst.copy_(host,non_blocking=nonblocking)
            emit("api_return",i)
            torch.cuda.synchronize()
            emit("completed",i,completion="host_synchronize_return")
            emit("verify_begin",i)
            actual=host if role=="d2h" else (dst if role=="h2d" else gx).cpu()
            torch.cuda.synchronize()
            actual[actual==0]=0.0
            receipt=payload_receipt(expected_bytes,actual.contiguous().numpy().tobytes())
            emit("verified",i,tensor_role=role,**receipt)
            if not receipt["ok"]:
                emit("run_end",ok=False,first_failed_operation=i)
                return False
            if role=="h2d":gx,dst=dst,gx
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
    p.add_argument("--pci-bdf")
    p.add_argument("--accept-display-risk",action="store_true")
    a=p.parse_args()
    validate(a.lane,a.size,a.iterations,a.pinned,a.renew,a.nonblocking)
    if not a.arm:
        print("Plan only; no HIP initialized.")
        return 0
    token=DISPLAY_ACK if a.accept_display_risk else ACK
    if not sys.stdin.isatty() or input("Save work; this may wedge the GPU. Type "+token+": ")!=token:
        print("Disarmed.")
        return 2
    if a.runtime_manifest is None:p.error("runtime manifest required")
    expected=json.loads(a.runtime_manifest.read_text())
    if set(expected)!=set(FAMILIES) or any(not isinstance(v,str) or len(v)!=64 or any(c not in "0123456789abcdef" for c in v) for v in expected.values()):
        p.error("manifest requires three lowercase SHA256 hashes")
    if not a.pci_bdf:p.error("explicit non-boot PCI BDF required")
    device=pci_identity(a.pci_bdf,allow_display=a.accept_display_risk)
    with a.output.open("x") as fp:
        fp.write(json.dumps(dict(stage="preflight",schema=2,lane=a.lane,iterations=a.iterations,
            boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
            monotonic_ns=time.monotonic_ns(),pid=os.getpid(),runtime_manifest=expected,device_identity=device,display_risk_accepted=a.accept_display_risk))+"\n")
        fp.flush();os.fsync(fp.fileno())
        import torch
        return 0 if run(torch,fp,a.lane,a.size,a.iterations,a.pinned,a.renew,a.nonblocking,expected,device) else 1
if __name__=="__main__":sys.exit(main())
