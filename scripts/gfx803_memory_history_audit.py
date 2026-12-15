#!/usr/bin/env python3
"""Historical wall-clock journal audit; never invent boot/monotonic identity."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path
from gfx803_incident_join import digest
from gfx803_gmc8_vm_fault_decode import decode

PATTERNS={
 "host_lockup":r"soft lockup|hard lockup|watchdog|rcu.*(?:stall|starv)|hung task|blocked for more than",
 "host_pressure":r"out of memory|oom.kill|allocation failure|NFS.*not responding|I/O error",
 "sdma":r"\bsdma","aer":r"\bAER\b|PCIe Bus Error",
 "userptr_restore":r"restore_userptr_worker","preempt":r"unsuccessful queues preemption",
 "kiq":r"ring kiq.*test failed","full_reset":r"GPU reset\(\d+\) succeeded",
 "soft_reset":r"Successful gfx_v8_0 IP block soft reset","vmfault":r"VM fault \(",
 "gart":r"PCIE GART.*enabled","edc":r"Failed to populate edc leakage registers",
 "smu_response":r"SMU message.*(?:failed|not supported)",
}
FAULT=re.compile(r"VM fault \((0x[0-9a-f]+), vmid (\d+), pasid (\d+)\) at page (\d+), (read|write) from '([^']+)' \((0x[0-9a-f]+)\)",re.I)
STATUS=re.compile(r"VM_CONTEXT1_PROTECTION_FAULT_STATUS\s+(0x[0-9a-f]+)",re.I)
DEVICE=re.compile(r"amdgpu ([0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]):",re.I)

def audit(lines):
    counts={k:0 for k in PATTERNS};first={k:None for k in PATTERNS}
    rings=Counter();faults=[];pending=None
    for n,line in enumerate(lines,1):
        clock=line[:15];dev=DEVICE.search(line);dev=dev[1] if dev else None
        for k,p in PATTERNS.items():
            if re.search(p,line,re.I):
                counts[k]+=1
                if first[k] is None:first[k]=dict(line=n,clock=clock)
        m=re.search(r"ring (\S+) timeout",line)
        if m:rings[m[1]]+=1
        s=STATUS.search(line)
        m=FAULT.search(line)
        if m:
            row=dict(line=n,clock=clock,device=dev,vmid=int(m[2]),pasid=int(m[3]),
                     page=int(m[4]),access=m[5],client=m[6],protection_bits=int(m[1],16),
                     decoded=None)
            # Only adjacent status record, same explicit device and clock.
            if pending and dev and pending[:3]==(n-1,clock,dev):
                d=decode(pending[3],int(m[7],16))
                if d["vmid"]==row["vmid"] and d["protections_bits"]==row["protection_bits"] and d["access"]==row["access"]:
                    row["decoded"]=d
            faults.append(row)
        pending=(n,clock,dev,int(s[1],16)) if s else None
    return dict(records=len(lines),counts=counts,first=first,ring_timeout_records=dict(rings),
                faults=faults,clock="wall_seconds_no_boot_identity",root_cause="unresolved",
                absent_patterns_are_not_exclusions=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--journal",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    report=audit(a.journal.read_text(errors="replace").splitlines())
    report["source"]=digest(a.journal)
    with a.output.open("x") as f:json.dump(report,f,indent=2)
if __name__=="__main__":main()
