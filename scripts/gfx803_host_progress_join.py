#!/usr/bin/env python3
"""Offline host progress evidence: interval deltas, never causal inference."""
import argparse
import json
from pathlib import Path
from gfx803_host_progress import counters
from gfx803_incident_join import digest
from gfx803_host_progress_history import historical,load_jsonl

def delta(a,b):
    if len(a)!=len(b) or any(y<x for x,y in zip(a,b)):return None
    return [y-x for x,y in zip(a,b)]

def psi(raw):
    out={}
    for line in (raw or "").splitlines():
        parts=line.split()
        if parts and parts[0] in ("some","full"):
            for p in parts[1:]:
                if p.startswith("total=") and p[6:].isdigit():
                    out[parts[0]]=[int(p[6:])]
    return out

def irq(raw):
    lines=(raw or "").splitlines()
    if not lines:return {}
    cpus=lines[0].split()
    if not cpus or not all(c.startswith("CPU") and c[3:].isdigit() for c in cpus):
        return {}
    out={}
    for line in lines[1:]:
        key,sep,rest=line.partition(":")
        if not sep:continue
        parts=rest.split()
        n=len(cpus)
        if len(parts)<n or not all(x.isdigit() for x in parts[:n]):continue
        # Include label and CPU identity to avoid joining reassigned IRQs.
        label=key.strip()+":"+" ".join(parts[n:])
        for cpu,val in zip(cpus,parts[:n]):
            out[(label,cpu)]=[int(val)]
    return out

def mapped_delta(a,b):
    return {str(k):d[0] for k in a.keys()&b.keys()
            if (d:=delta(a[k],b[k])) is not None and len(d)==1}

def relation(a,b):
    """Only compare explicitly aligned monotonic intervals on the same boot."""
    if not a.get("boot_id") or a.get("boot_id")!=b.get("boot_id"):
        return "unobserved"
    if a.get("clock")!="monotonic_ns" or b.get("clock")!="monotonic_ns":
        return "unobserved"
    if any(type(e.get(k)) is not int or e[k]<0 for e in (a,b)
           for k in ("lo","hi")) or any(e["lo"]>e["hi"] for e in (a,b)):
        return "unobserved"
    if a["hi"]<b["lo"]:return "before"
    if b["hi"]<a["lo"]:return "after"
    return "overlap"

def discriminate(events):
    """Scoped supplied observations only; not live trace authentication.

    Dependency IDs must denote the same actual operation, not mere proximity.
    A timeout alone or counter silence never proves device nonprogress.
    """
    pairs=(("runnable_delayed","device_needs_worker","worker_starvation"),
           ("lock_wait","dependency_blocked","lock_dependency"),
           ("device_writeback","host_completion_delayed","completion_delay"),
           ("device_nonprogress","host_service_verified","device_nonprogress"))
    findings=[]
    for left,right,label in pairs:
        for a in events:
            if a.get("kind")!=left:continue
            for b in events:
                if b.get("kind")!=right:continue
                scope=("boot_id","device","dependency")
                if any(not a.get(k) or a.get(k)!=b.get(k) for k in scope):continue
                order=relation(a,b)
                if order=="unobserved":continue
                # These describe overlapping conditions, not a universal cause.
                findings.append(dict(hypothesis=label,dependency=a["dependency"],
                    order=order,status="candidate_supported" if order=="overlap" else "ambiguous"))
    return dict(findings=findings,root_cause="unresolved")

def memory_gauges(raw):
    """MemAvailable and logical swap are gauges, not cumulative counters."""
    fields={}
    for line in (raw or "").splitlines():
        parts=line.split()
        if len(parts)==3 and parts[0].endswith(":") and parts[1].isdigit() and parts[2]=="kB":
            fields[parts[0][:-1]]=int(parts[1])*1024
    keys=("MemTotal","MemAvailable","SwapTotal","SwapFree")
    if any(k not in fields for k in keys):return None
    m,a,s,f=(fields[k] for k in keys)
    if not 0<=a<=m or m<=0 or not 0<=f<=s:return None
    return dict(mem_total_bytes=m,mem_available_bytes=a,swap_total_bytes=s,
                swap_used_bytes=s-f,swap_used_fraction=(s-f)/s if s else None)

def memory_counter_delta(a,b):
    # Deliberately allowlist cumulative event counts; nr_* are gauges.
    prefixes=("pgscan_","pgsteal_","allocstall_")
    names={"pswpin","pswpout","pgfault","pgmajfault","oom_kill"}
    x=counters(a);y=counters(b)
    return mapped_delta({k:v for k,v in x.items() if k in names or k.startswith(prefixes)},y)

def analyse(rows):
    out=[]
    prev=None
    for row in rows:
        if row.get("event")!="host_sample":continue
        if prev is not None:
            a,b=prev,row
            valid=(bool(a.get("boot_id")) and a.get("boot_id")==b.get("boot_id")
                   and b["seq"]==a["seq"]+1 and a["end_ns"]<=b["monotonic_ns"]
                   and a.get("dropped_before")==b.get("dropped_before"))
            item=dict(start_ns=a["monotonic_ns"],end_ns=b["end_ns"],boot_id=b.get("boot_id"),
                      continuous=valid,cpu={},tasks={},verdict="unobserved")
            if valid:
                x=counters(a["raw"].get("stat"));y=counters(b["raw"].get("stat"))
                for k in x.keys()&y.keys():
                    if k.startswith("cpu"):
                        d=delta(x[k],y[k])
                        if d is not None and len(d)>=8:
                            total=sum(d[:8])
                            item["cpu"][k]=dict(total_ticks=total,
                                busy_ticks=total-d[3]-d[4],iowait_ticks=d[4])
                ta={(t["tid"],t["start_ticks"]):t for t in a["tasks"] if t}
                for t in b["tasks"]:
                    if not t:continue
                    old=ta.get((t["tid"],t["start_ticks"]))
                    if old and old.get("schedstat") and t.get("schedstat"):
                        item["tasks"][str(t["tid"])]=dict(
                            delta=delta(old["schedstat"],t["schedstat"]),state=t["state"])
                for name in ("cpu","memory","io"):
                    key="pressure/"+name
                    item.setdefault("psi_total_us_delta",{})[name]=mapped_delta(
                        psi(a["raw"].get(key)),psi(b["raw"].get(key)))
                item["vmstat_delta"]=memory_counter_delta(a["raw"].get("vmstat"),b["raw"].get("vmstat"))
                item["memory_gauges"]={"start":memory_gauges(a["raw"].get("meminfo")),
                                       "end":memory_gauges(b["raw"].get("meminfo"))}
                for key in ("interrupts","softirqs"):
                    item[key+"_count_delta"]=mapped_delta(irq(a["raw"].get(key)),irq(b["raw"].get(key)))
                item["verdict"]="observed_counters_not_causal"
            out.append(item)
        prev=row
    return dict(intervals=out,causal_attribution="unresolved",
                gpu_progress="unobserved",irq_latency="unobserved",lock_ownership="unobserved")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--events",type=Path,help="offline normalized scoped monotonic event JSONL")
    p.add_argument("--journal-json",type=Path)
    p.add_argument("--heartbeat",type=Path)
    p.add_argument("--preflight",type=Path)
    a=p.parse_args()
    rows,bad=load_jsonl(a.input)
    report=analyse(rows)
    report["source"]=digest(a.input)
    report["malformed_lines"]=bad
    report["capture_complete"]=not bad and bool(rows) and rows[-1].get("event")=="host_capture_end" and rows[-1].get("dropped")==0
    if a.journal_json or a.heartbeat:
        report["history"]=historical(a.journal_json,a.heartbeat,a.preflight)
    if a.events:
        report["scoped_events"]=discriminate([json.loads(x) for x in a.events.read_text().splitlines() if x.strip()])
        report["event_source"]=digest(a.events)
    with a.output.open("x") as fp:json.dump(report,fp,indent=2)

if __name__=="__main__":main()
