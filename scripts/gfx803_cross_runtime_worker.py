#!/usr/bin/env python3
"""Bounded normal-operation capture using the existing DASHICORE resident owner.
Dry by default; independent recoverable non-display hardware only. No replay,
reset, pressure escalation, direct shared BO, or implicit fallback.
"""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
from gfx803_cross_runtime import ROLES,expected,sha
from gfx803_memory_runtime import pci_identity,hip_pci_identity,mapped_identity,verify_expected,FAMILIES,file_identity

CORE_HEAD="6a47eb1bcc435c32c80fe679d87c6b0b33d3def5"
ROUTE_OWNERS={"vulkan":("vulkan",)*6,"coupled":("vulkan","vulkan","hip","hip","hip","vulkan")}
ACK="INDEPENDENT RECOVERABLE GPU"
SIZE=4096

def initial():
    return struct.pack("<1024f",*(j%7-3 for j in range(1024)))

def normalized(raw):
    if not isinstance(raw,bytes) or len(raw)!=SIZE:raise ValueError("exact FP32 payload required")
    return struct.pack("<1024f",*(0.0 if x==0 else x for x in struct.unpack("<1024f",raw)))

def durable(path,raw):
    with path.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(path.parent,os.O_DIRECTORY|os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)

def execute(route,owners,emit,save):
    """Actual dependent payload handoff. Injected owner interface for CPU tests."""
    if route not in ROUTE_OWNERS or set(owners)!=set(ROUTE_OWNERS[route]):raise ValueError("explicit route owners")
    sequence=ROUTE_OWNERS[route]
    emit("initial_upload_begin",owner="vulkan")
    q=owners["vulkan"].upload(initial())
    emit("initial_upload_return",owner="vulkan",receipt=q)
    host=None
    for i,(role,name) in enumerate(zip(ROLES,sequence)):
        owner=owners[name]
        emit("operation_begin",operation=i,role=role,owner=name)
        if role=="gemm":
            q=owner.gemm();raw=None
        elif role=="d2h":
            host,q=owner.read();raw=host
        else:
            if host is None:raise ValueError("missing actual host payload")
            q=owner.upload(host);raw=None
        emit("operation_return",operation=i,role=role,owner=name,receipt=q)
        if raw is None:
            emit("verify_read_begin",operation=i,role=role,owner=name)
            raw,q=owner.read()
            emit("verify_read_return",operation=i,role=role,owner=name,receipt=q)
        result=normalized(raw)
        want=expected(i)
        save(i,role,raw)
        emit("verified",operation=i,role=role,owner=name,raw_sha256=sha(raw),
             observed_sha256=sha(result),expected_sha256=sha(want),ok=result==want)
        if result!=want:
            emit("payload_end",ok=False,first_failed_operation=i);return False
    emit("payload_end",ok=True);return True

def load_core(root):
    root=root.resolve(strict=True)
    head=subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True,timeout=10).strip()
    if head!=CORE_HEAD:raise ValueError("pinned DASHICORE resident owner required")
    if subprocess.check_output(["git","-C",str(root),"status","--porcelain","--untracked-files=no"],text=True,timeout=10).strip():
        raise ValueError("clean tracked DASHICORE source required")
    sys.path.insert(0,str(root))
    try:m=importlib.import_module("gpu_vulkan_stream")
    finally:sys.path.remove(str(root))
    for n in ("gpu_vulkan_stream","gpu_vulkan_dispatcher","gpu_common_methods"):
        if Path(sys.modules[n].__file__).resolve()!=root/(n+".py"):
            raise ValueError("unexpected DASHICORE module "+n)
    return m,root

def vulkan_pci(core,s,expected_device):
    """Require PCI bus info of actual physical device, not just vendor/model."""
    vk=core.vk
    extensions=vk.vkEnumerateDeviceExtensionProperties(s.handles.physical_device,None)
    if not any(p.extensionName=="VK_EXT_pci_bus_info" for p in extensions):
        raise ValueError("Vulkan PCI bus identity unavailable")
    pci=vk.VkPhysicalDevicePCIBusInfoPropertiesEXT()
    props=vk.VkPhysicalDeviceProperties2(pNext=pci)
    vk.vkGetPhysicalDeviceProperties2(s.handles.physical_device,props)
    bdf=f"{pci.pciDomain:04x}:{pci.pciBus:02x}:{pci.pciDevice:02x}.{pci.pciFunction}"
    if pci_identity(bdf)!=expected_device:raise ValueError("Vulkan device mismatch")
    return dict(bdf=bdf,device=s.device_info,queue_family=s.handles.queue_family_index)

def vulkan_maps():
    paths=set()
    for line in Path("/proc/self/maps").read_text().splitlines():
        parts=line.split(None,5)
        if len(parts)!=6:continue
        p=parts[5];name=Path(p).name
        if name.startswith(("libvulkan.so","libvulkan_radeon.so")):
            if not p.startswith("/") or p.endswith(" (deleted)"):raise ValueError("unverifiable Vulkan library")
            paths.add(p)
    result=[file_identity(p) for p in sorted(paths)]
    if not any(Path(x["path"]).name.startswith("libvulkan_radeon.so") for x in result):
        raise ValueError("RADV mapping required")
    return result

class Vulkan:
    def __init__(self,core,stream,np):
        self.s=stream;self.np=np;self.current="a"
        for name in ("a","b","w"):stream.buffer(name,(32,32),np.float32)
        self.weight=stream.record((),uploads=("w",))
        self.uploads={n:stream.record((),uploads=(n,)) for n in ("a","b")}
        self.reads={n:stream.record((),downloads=(n,)) for n in ("a","b")}
        self.gemms={}
        for src,dst in (("a","b"),("b","a")):
            stage=core.Stage("matmul_micro_8x8",(core.Port(src,"r"),core.Port("w","r"),core.Port(dst,"w")),
                             (4,4,1),struct.pack("<3I",32,32,32))
            self.gemms[src]=(dst,stream.record((stage,)))
    def setup(self):
        return self.weight.run({"w":self.np.eye(32,dtype=self.np.float32)*2})[1]
    def upload(self,raw):
        a=self.np.frombuffer(raw,dtype="<f4").reshape(32,32).copy()
        return self.uploads[self.current].run({self.current:a})[1]
    def gemm(self):
        dst,p=self.gemms[self.current]
        _,q=p.run();self.current=dst;return q
    def read(self):
        out,q=self.reads[self.current].run()
        return out[self.current].astype("<f4",copy=False).tobytes(),q

class Hip:
    def __init__(self,torch,np):
        self.t=torch;self.np=np;self.x=None
    def setup(self):
        self.w=self.t.eye(32,dtype=self.t.float32).mul(2).cuda()
        self.t.cuda.synchronize()
        return {"completion":"host_synchronize_return"}
    def upload(self,raw):
        self.x=self.t.from_numpy(self.np.frombuffer(raw,dtype="<f4").reshape(32,32).copy()).cuda()
        self.t.cuda.synchronize();return {"completion":"host_synchronize_return"}
    def gemm(self):
        self.x=self.t.mm(self.x,self.w);self.t.cuda.synchronize()
        return {"completion":"host_synchronize_return"}
    def read(self):
        a=self.x.cpu();self.t.cuda.synchronize()
        return a.numpy().astype("<f4",copy=False).tobytes(),{"completion":"host_synchronize_return"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--route",choices=ROUTE_OWNERS,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--core-root",type=Path)
    p.add_argument("--device-index",type=int,default=0)
    p.add_argument("--pci-bdf")
    p.add_argument("--runtime-manifest",type=Path)
    p.add_argument("--arm",action="store_true")
    a=p.parse_args()
    if not a.arm:
        print(json.dumps(dict(route=a.route,owners=ROUTE_OWNERS[a.route],core_head=CORE_HEAD,auto_execute=False)));return 0
    if not a.core_root or not a.pci_bdf or a.device_index<0:p.error("explicit pinned owner and PCI identity required")
    if a.route=="coupled" and not a.runtime_manifest:p.error("HIP manifest required")
    if not sys.stdin.isatty() or input("Independent recoverable non-display hardware only. Type "+ACK+": ")!=ACK:return 2
    device=pci_identity(a.pci_bdf)
    if device["boot_vga"]!="0":p.error("display GPU refused")
    a.output.mkdir()
    boot=Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    run=os.urandom(12).hex()
    with (a.output/"route.jsonl").open("x") as f:
        def emit(stage,**kw):
            f.write(json.dumps(dict(stage=stage,route=a.route,boot_id=boot,run_id=run,pid=os.getpid(),
                  monotonic_ns=time.monotonic_ns(),**kw),allow_nan=False)+"\n")
            f.flush();os.fsync(f.fileno())
        def save(i,role,raw):durable(a.output/f"{i:02d}-{role}.f32",raw)
        emit("preflight",device_identity=device,core_head=CORE_HEAD,kernel=os.uname().release)
        core,root=load_core(a.core_root)
        import numpy as np
        owners={}
        hip_identity=None
        if a.route=="coupled":
            manifest=json.loads(a.runtime_manifest.read_text())
            import torch
            props=torch.cuda.get_device_properties(0)
            if not torch.version.hip or str(props.gcnArchName).split(":")[0]!="gfx803":raise ValueError("HIP gfx803 required")
            hip_identity=mapped_identity(Path("/proc/self/maps").read_text().splitlines())
            verify_expected(hip_identity,manifest);hip_pci_identity(hip_identity,device)
            owners["hip"]=Hip(torch,np)
        emit("vulkan_init_begin")
        with core.ResidentStream(device_index=a.device_index,max_allocation_bytes=16*1024**2,
                vendor_id=0x1002,shader_dir=root/"spv"/"comp") as s:
            vk_identity=vulkan_pci(core,s,device)
            libs=vulkan_maps()
            if a.route=="vulkan" and any(x in Path("/proc/self/maps").read_text() for x in FAMILIES):
                raise ValueError("unexpected HIP runtime in Vulkan-only process")
            emit("runtime",device_identity=device,vulkan=vk_identity,vulkan_libraries=libs,
                 hip_identity=hip_identity,shader=file_identity(root/"spv"/"comp"/"matmul_micro_8x8.comp"),
                 core_head=CORE_HEAD,kernel=os.uname().release)
            owners["vulkan"]=Vulkan(core,s,np)
            for name,owner in owners.items():
                emit("owner_setup_begin",owner=name)
                emit("owner_setup_return",owner=name,receipt=owner.setup())
            ok=execute(a.route,owners,emit,save)
            emit("close_begin")
        emit("run_end",ok=ok)
    return 0 if ok else 1

if __name__=="__main__":sys.exit(main())
