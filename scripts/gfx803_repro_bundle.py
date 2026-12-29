#!/usr/bin/env python3
"""Read-only capture closure. Preserve prefix evidence, never infer hardware health."""
import hashlib
import json
from pathlib import Path
from gfx803_memory_progress import audit_gpu, comparison_plan
from gfx803_incident_join import correlate_repro_journal

def stream(path):
    try:raw=path.read_bytes()
    except OSError:return [],dict(status="unreadable")
    rows=[];bad=[]
    for n,line in enumerate(raw.splitlines(),1):
        try:
            row=json.loads(line)
            if not isinstance(row,dict):raise ValueError("object required")
        except (ValueError,UnicodeError):
            bad.append(n)
            continue
        if not bad:rows.append(row)
    return rows,dict(status="damaged" if bad or (raw and not raw.endswith(b"\n")) else "read",
                     sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw),
                     malformed_lines=bad,prefix_records=len(rows))

def host_coverage(rows,supervisor):
    if len(rows)<3:return False
    start,end=(supervisor.get(k) for k in ("worker_start_ns","worker_end_ns"))
    boot=supervisor.get("boot_id")
    if not boot or type(start) is not int or type(end) is not int or not 0<=start<=end:return False
    footer=rows[-1];samples=rows[:-1]
    if (footer.get("event")!="host_capture_end" or footer.get("dropped")!=0 or
        footer.get("samples_attempted")!=len(samples)):return False
    prev=-1
    for n,s in enumerate(samples):
        lo,hi=s.get("monotonic_ns"),s.get("end_ns")
        if (s.get("event")!="host_sample" or s.get("boot_id")!=boot or
            type(s.get("seq")) is not int or s["seq"]!=n or s.get("dropped_before")!=0 or
            type(lo) is not int or type(hi) is not int or not 0<=lo<=hi or lo<prev):return False
        prev=hi
    return samples[0]["end_ns"]<=start and samples[-1]["monotonic_ns"]>=end

def close_capture(out,supervisor):
    memory,ms=stream(out/"memory.jsonl")
    host,hs=stream(out/"host.jsonl")
    journal,js=stream(out/"kernel.jsonl")
    audit=audit_gpu(memory)
    scoped=bool(memory and supervisor.get("boot_id")==memory[0].get("boot_id") and
        type(supervisor.get("worker_start_ns")) is int and
        all(e.get("boot_id")==supervisor["boot_id"] and type(e.get("monotonic_ns")) is int and
            e["monotonic_ns"]>=supervisor["worker_start_ns"] and
            (supervisor.get("worker_end_ns") is None or
             (type(supervisor["worker_end_ns"]) is int and e["monotonic_ns"]<=supervisor["worker_end_ns"]))
            for e in memory))
    if scoped and supervisor.get("worker_pid") is not None:
        scoped=memory[0].get("pid")==supervisor["worker_pid"]
    correlation=correlate_repro_journal(memory if scoped else [],journal,supervisor)
    evidence=dict(memory=ms,host=hs,kernel=js)
    reasons=[]
    if any(s["status"]!="read" for s in evidence.values()):reasons.append("capture_missing_or_damaged")
    if not scoped:reasons.append("worker_scope_unconfirmed")
    arm=supervisor.get("arm_name")
    conf=comparison_plan()["arms"].get(arm) if isinstance(arm,str) else None
    if conf is None or len(memory)<2:reasons.append("arm_unconfirmed")
    else:
        config=dict(conf);config["bytes"]=config.pop("size")
        if any(type(memory[1].get(k)) is not type(v) or memory[1][k]!=v for k,v in config.items()):
            reasons.append("arm_configuration_mismatch")
    if audit["status"]!="payloads_verified":reasons.append(audit["status"])
    if supervisor.get("status")!="worker_returned" or supervisor.get("worker_rc")!=0:
        reasons.append("worker_not_successful")
    if not host_coverage(host,supervisor) or supervisor.get("observer_rc")!=0:
        reasons.append("host_coverage_incomplete")
    if (supervisor.get("kernel_follower_alive_at_end") is not True or
        supervisor.get("kernel_writer_drained") is not True or not journal or correlation.get("excluded_rows")):
        reasons.append("kernel_capture_incomplete")
    # Registration/eviction messages alone are not failures. Other matched
    # incident patterns require review even when the payloads verified.
    benign={"svm_registration","svm_eviction"}
    if any(set(e["kinds"])-benign for e in correlation["events"]):
        reasons.append("incident_pattern_observed")
    return dict(status="finite_observation_complete" if not reasons else "review_required",
                reasons=reasons,sources=evidence,audit=audit,correlation=correlation,
                root_cause="unresolved",hardware_health="unestablished",release_admitted=False)
