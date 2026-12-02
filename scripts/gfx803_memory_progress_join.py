#!/usr/bin/env python3
"""Offline memory/host receipt join; observations, never causal attribution."""
import argparse
import json
from pathlib import Path
from gfx803_host_progress_history import load_jsonl
from gfx803_host_progress_join import analyse as host_analyse
from gfx803_memory_progress import analyse as memory_analyse, STAGES, audit_gpu
from gfx803_incident_join import digest

def join(memory,host,threshold_ns):
    if type(threshold_ns) is not int or threshold_ns<=0:
        raise ValueError("positive explicit observation threshold")
    h=host_analyse(host)
    strict=None
    if memory and isinstance(memory[0],dict) and memory[0].get("schema")==2:
        strict=audit_gpu(memory)
        if strict["status"]=="invalid_receipt":
            return dict(strict_gpu=strict,host=h,root_cause="unresolved",engine_route="unobserved")
    m=memory_analyse([e for e in memory if isinstance(e,dict)])
    rows={}
    accepted={tuple(op["scope"]) for op in m["operations"]}
    for e in memory:
        if not isinstance(e,dict) or e.get("stage") not in STAGES:continue
        key=tuple(e.get(k) for k in ("boot_id","run_id","backend","lane","operation"))
        if not all(isinstance(k,str) for k in key[:-1]) or type(key[-1]) is not int:continue
        if key in accepted:rows.setdefault(key,[]).append(e)
    for op in m["operations"]:
        events=rows[tuple(op["scope"])]
        op["host_context"]=[]
        if op["status"]=="invalid_sequence":continue
        lo=events[0]["monotonic_ns"]
        hi=events[-1]["monotonic_ns"]
        # Counter samples bracket activity; they cannot establish service of
        # a particular GPU dependency or explain an observed delay.
        for interval in h["intervals"]:
            if (interval["continuous"] and interval["boot_id"]==op["scope"][0]
                and interval["start_ns"]<=hi and interval["end_ns"]>=lo):
                op["host_context"].append(interval)
        op["flags"]=[]
        if op["status"]=="verification_failed":
            op["flags"].append("data_mismatch")
        if op["status"]=="incomplete_observation":
            op["flags"].append("missing_stage_not_proof_of_stall")
        latency=op["submit_to_complete_ns"]
        if latency is not None and latency>threshold_ns:
            op["flags"].append("observed_wall_latency_above_declared_threshold")
        if not op["host_context"]:
            op["flags"].append("host_context_unobserved")
    return dict(memory=m,strict_gpu=strict,host=h,threshold_ns=threshold_ns,
                root_cause="unresolved",engine_route="unobserved",
                note="Wall timings include instrumentation and scheduling; no automatic replay or escalation.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("memory","host","output"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--threshold-ns",type=int,required=True)
    a=p.parse_args()
    m,mb=load_jsonl(a.memory);h,hb=load_jsonl(a.host)
    report=join(m,h,a.threshold_ns)
    report["sources"]=[digest(a.memory),digest(a.host)]
    report["malformed_lines"]={"memory":mb,"host":hb}
    with a.output.open("x") as f:json.dump(report,f,indent=2)
if __name__=="__main__":main()
