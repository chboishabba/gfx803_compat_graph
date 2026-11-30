#!/usr/bin/env python3
"""Offline host progress evidence: interval deltas, never causal inference."""
import argparse
import json
from pathlib import Path
from gfx803_host_progress import counters
from gfx803_incident_join import digest

def delta(a,b):
    if len(a)!=len(b) or any(y<x for x,y in zip(a,b)):return None
    return [y-x for x,y in zip(a,b)]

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
                item["verdict"]="observed_counters_not_causal"
            out.append(item)
        prev=row
    return dict(intervals=out,causal_attribution="unresolved",
                gpu_progress="unobserved",irq_latency="unobserved",lock_ownership="unobserved")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    rows=[json.loads(x) for x in a.input.read_text().splitlines() if x.strip()]
    report=analyse(rows)
    report["source"]=digest(a.input)
    with a.output.open("x") as fp:json.dump(report,fp,indent=2)

if __name__=="__main__":main()
