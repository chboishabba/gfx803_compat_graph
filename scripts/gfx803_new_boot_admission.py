#!/usr/bin/env python3
"""Read-only fresh-boot operational admission, NOT physical retirement proof.

No GPU submissions, reset, driver binding or device open. A new kernel
lifetime plus passive evidence permits bounded monitored acceptance only.
A reboot need not remove power; no residual-state or retirement proof follows.
"""
import argparse, hashlib, json, os, re, subprocess, time
from pathlib import Path

FAULT = re.compile(r"amdgpu.*(?:timeout|timed out|GPU reset|GPU fault|page fault|VM fault|VRAM.*lost|failed to (?:evict|preempt|quiesce)|ring.*stall)|\bkfd\b.*(?:timeout|timed out|failed|hang)|QCM.*(?:timeout|timed out)|GPU recovery|TC[0-9]+.*fault|GPU HANG", re.I)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def assess(device, boot_id, faults, rows):
    if not faults or not rows:
        raise ValueError("fault inventory and current boot journal required")
    for f in faults:
        if f.get("device") != device or not f.get("boot_id") or f["boot_id"] == boot_id:
            raise ValueError("same-boot or foreign fault: refuse fresh-boot admission")
    if any(r.get("_BOOT_ID","").replace("-","") != boot_id.replace("-","") for r in rows):
        raise ValueError("journal boot mismatch")
    if not any("Linux version " in str(r.get("MESSAGE","")) for r in rows):
        raise ValueError("kernel boot-start record missing; journal coverage not admitted")
    if any(FAULT.search(str(r.get("MESSAGE",""))) for r in rows):
        raise ValueError("current boot contains GPU fault/reset evidence")
    if not any(device in str(r.get("MESSAGE","")) and "amdgpu" in str(r.get("MESSAGE","")).lower() for r in rows):
        raise ValueError("selected device initialization evidence missing")
    cursor=rows[-1].get("__CURSOR")
    if not isinstance(cursor,str) or not cursor:
        raise ValueError("journal cursor missing")
    return cursor

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--device",required=True);p.add_argument("--fault",type=Path,action="append",required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--accept-residual-state-risk",action="store_true",required=True)
    a=p.parse_args()
    if not re.fullmatch(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]",a.device):
        raise ValueError("PCI BDF required")
    boot_id=Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    dev=Path("/sys/bus/pci/devices")/a.device
    if (dev/"vendor").read_text().strip()!="0x1002" or (dev/"driver").resolve(strict=True).name!="amdgpu":
        raise ValueError("AMD device not bound to amdgpu")
    if not Path("/dev/kfd").is_char_device() or not any((dev/"drm").glob("renderD*")):
        raise ValueError("KFD/render device missing")
    raw_faults=[f.read_bytes() for f in a.fault]
    faults=[json.loads(raw) for raw in raw_faults]
    q=subprocess.run(["journalctl","-k","-b","-o","json","--no-pager"],capture_output=True,timeout=10,check=True)
    rows=[json.loads(line) for line in q.stdout.splitlines() if line.strip()]
    cursor=assess(a.device,boot_id,faults,rows)
    if Path("/proc/sys/kernel/random/boot_id").read_text().strip()!=boot_id:
        raise ValueError("boot changed")
    a.output.mkdir(parents=True,exist_ok=False)
    def store(name,raw):
        with (a.output/name).open("xb") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
    store("kernel.jsonl",q.stdout)
    for i,raw in enumerate(raw_faults):store("fault-%d.json"%i,raw)
    result=dict(schema="gfx803.new-boot-operational.v1",device=a.device,boot_id=boot_id,
        fault_sha256=[digest(raw) for raw in raw_faults],journal_sha256=digest(q.stdout),
        end_cursor=cursor,kernel_release=os.uname().release,observed_ns=time.time_ns(),
        operator_residual_state_risk_accepted=True,power_removal_verified=False,operational_candidate=True,
        physical_retirement_certified=False,recovery_admitted=False,hardware_generation=None,
        gpu_commands=0,scope="bounded monitored acceptance in a different kernel lifetime; no physical recovery claim")
    store("receipt.json",(json.dumps(result,allow_nan=False)+"\n").encode())
    fd=os.open(a.output,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    print(json.dumps(result,allow_nan=False))
if __name__=="__main__":main()
