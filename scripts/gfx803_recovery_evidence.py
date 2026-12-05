#!/usr/bin/env python3
"""Retrospective evidence adapter. Negative evidence never certifies readiness."""
import json
import hashlib
import os
from pathlib import Path
from gfx803_reset_wave_chronology import analyse
from gfx803_kfd_event_correlation import correlate

def evidence(journal_lines, svm_events):
    chron=analyse(journal_lines)
    svm=correlate(svm_events)
    return {
        "schema":1,
        "reported_reset_successes":len(chron["reset_successes"]),
        "success_then_fault":chron["key_findings"]["success_then_fault_count"],
        "svm_overlap_witnesses":svm["witnesses"],
        "svm_status":svm["status"],
        "readiness_witnesses":[],
        "device_recovery_proven":False,
        "reason":"journal and notifier ordering do not authenticate fresh resource completion",
        "gpu_commands":0
    }

def lila_fault_handoff(raw, evidence_raw, assembly=None):
    """Negative/advisory handoff only. Model witnesses cannot authorize release."""
    fault=json.loads(raw)
    if fault.get("schema")=="x369.supervisor-fault.v1":
        # Parent latch exists independently of the child's lease lock.
        # Its predecessor is not the actual child attempt identity.
        if assembly is not None:raise ValueError("supervisor fault cannot bind a model assembly")
        if (fault.get("reason")!="termination_required"
                or fault.get("physical_retirement_certified") is not False
                or type(fault.get("pid")) is not int or fault["pid"]<=0):
            raise ValueError("invalid unresolved supervisor fault")
        for key in ("device","boot_id","kernel_cursor"):
            if not isinstance(fault.get(key),str) or not fault[key]:
                raise ValueError("missing supervisor fault identity: "+key)
        predecessor=fault.get("previous_attempt_id")
        if predecessor is not None and (not isinstance(predecessor,str) or not predecessor):
            raise ValueError("invalid predecessor identity")
        return dict(schema="gfx803.lila-supervisor-fault-handoff.v1",
            device=fault["device"],fault_boot_id=fault["boot_id"],child_pid=fault["pid"],
            previous_attempt_id=predecessor,actual_child_attempt_id=None,
            kernel_cursor=fault["kernel_cursor"],fault_generation=None,
            supervisor_fault_sha256=hashlib.sha256(raw).hexdigest(),
            evidence_sha256=hashlib.sha256(evidence_raw).hexdigest(),
            physical_retirement_certified=False,live_inventory_authenticated=False,
            recovery_admitted=False,gpu_commands=0,
            reason="unresolved parent termination latch; native authority not deployed")
    if fault.get("schema")!="x369.device-lease.v1" or fault.get("status") not in ("active","blocked","workload_returned"):
        raise ValueError("unresolved LILA fault required")
    for key in ("device","boot_id","attempt_id"):
        if not isinstance(fault.get(key),str) or not fault[key]:
            raise ValueError("missing fault identity: "+key)
    observed=fault.get("reset_generation")
    if observed is not None and (type(observed) is not int or observed<0):
        raise ValueError("invalid fault generation")
    candidate=None
    if assembly is not None:
        if (assembly.owner.boot,assembly.owner.device)!=(fault["boot_id"],fault["device"]):
            raise ValueError("assembly/fault scope mismatch")
        candidate=dict(generation=assembly.owner.generation,
            epoch=assembly.inventory_epoch,model_admitted=assembly.admitted(),
            outstanding_quarantine=len(assembly.owner.quarantined),
            old_allocations_unreleased=sum(not row.freed and row.generation!=assembly.owner.generation
                for row in assembly.owner.records.values()))
    return dict(schema="gfx803.lila-fault-handoff.v1",device=fault["device"],
        fault_boot_id=fault["boot_id"],fault_attempt_id=fault["attempt_id"],
        fault_generation=observed,fault_state_sha256=hashlib.sha256(raw).hexdigest(),
        evidence_sha256=hashlib.sha256(evidence_raw).hexdigest(),
        assembly_candidate=candidate,physical_retirement_certified=False,
        live_inventory_authenticated=False,recovery_admitted=False,
        reason="native device-generation and retirement authority not deployed",
        gpu_commands=0)

def main():
    import argparse
    from gfx803_kfd_event_correlation import load_jsonl
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--journal",type=Path)
    p.add_argument("--lila-fault",type=Path)
    p.add_argument("--fault-evidence",type=Path)
    p.add_argument("--svm-events",type=Path)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if a.lila_fault is not None:
        if a.fault_evidence is None or a.journal is not None:p.error("fault handoff requires --fault-evidence only")
        result=lila_fault_handoff(a.lila_fault.read_bytes(),a.fault_evidence.read_bytes())
    else:
        if a.journal is None:p.error("--journal required")
        result=evidence(a.journal.read_text().splitlines(),load_jsonl(a.svm_events) if a.svm_events else [])
    with a.out.open("x") as f:
        json.dump(result,f,indent=2)
        f.write("\n")
        f.flush();os.fsync(f.fileno())
if __name__=="__main__":main()
