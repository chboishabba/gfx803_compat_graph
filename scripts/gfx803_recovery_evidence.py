#!/usr/bin/env python3
"""Retrospective evidence adapter. Negative evidence never certifies readiness."""
import json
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

def main():
    import argparse
    from gfx803_kfd_event_correlation import load_jsonl
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--journal",type=Path,required=True)
    p.add_argument("--svm-events",type=Path)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    result=evidence(a.journal.read_text().splitlines(),load_jsonl(a.svm_events) if a.svm_events else [])
    with a.out.open("x") as f:
        json.dump(result,f,indent=2)
        f.write("\n")
if __name__=="__main__":main()
