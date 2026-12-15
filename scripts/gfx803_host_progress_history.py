#!/usr/bin/env python3
"""Offline journal-export and heartbeat adapters; no device access."""
import json
from pathlib import Path
from gfx803_incident_join import PATTERNS,digest

def journal_events(rows):
    out=[]
    for n,row in enumerate(rows,1):
        boot=row.get("_BOOT_ID")
        stamp=row.get("__MONOTONIC_TIMESTAMP")
        msg=row.get("MESSAGE")
        if not isinstance(boot,str) or not boot or not isinstance(msg,str):
            continue
        if not isinstance(stamp,str) or not stamp.isdigit():
            continue
        # Journal receive timestamp, NOT necessarily event occurrence time.
        for kind,pattern in PATTERNS.items():
            if pattern.search(msg):
                out.append(dict(kind=kind,boot_id=boot,clock="journal_receive_monotonic_ns",
                    lo=int(stamp)*1000,hi=int(stamp)*1000+999,line=n,
                    message=msg[:900],occurrence_time="unknown"))
    return out

def heartbeat_events(rows,boot):
    out=[]
    if not isinstance(boot,str) or not boot:return out
    for n,row in enumerate(rows,1):
        stamp=row.get("monotonic_ns")
        if row.get("event")!="host_alive" or type(stamp) is not int or stamp<0:continue
        if row.get("boot_id",boot)!=boot:continue
        out.append(dict(kind="collector_alive",boot_id=boot,clock="monotonic_ns",
                        lo=stamp,hi=stamp,line=n))
    return out

def align_wall(lo,hi,a,b,*,max_offset_change_ns=1000000):
    """Conservative conditional conversion between adjacent clock anchors.

    Assumes no unobserved wall-clock step between anchors; not authenticated.
    Returns None on out-of-window events or inconsistent clock offsets.
    """
    if not a.get("boot_id") or a.get("boot_id")!=b.get("boot_id"):return None
    keys=("realtime_ns","realtime_anchor_lo_ns","realtime_anchor_hi_ns")
    if any(type(x.get(k)) is not int for x in (a,b) for k in keys):return None
    if type(lo) is not int or type(hi) is not int:return None
    if not a["realtime_ns"]<=lo<=hi<=b["realtime_ns"]:return None
    offsets=[]
    for x in (a,b):
        l,h=x["realtime_anchor_lo_ns"],x["realtime_anchor_hi_ns"]
        if l>h:return None
        offsets.extend((l-x["realtime_ns"],h-x["realtime_ns"]))
    if max(offsets)-min(offsets)>max_offset_change_ns:return None
    return dict(boot_id=a["boot_id"],clock="conditional_monotonic_ns",
                lo=lo+min(offsets)-max_offset_change_ns,
                hi=hi+max(offsets)+max_offset_change_ns,
                assumption="no unobserved wall clock step")

def load_jsonl(path):
    rows=[];bad=[]
    with path.open() as fp:
        for n,line in enumerate(fp,1):
            if not line.strip():continue
            try:
                row=json.loads(line)
                if not isinstance(row,dict):raise ValueError("not object")
                rows.append(row)
            except (ValueError,TypeError):
                bad.append(n)
    return rows,bad

def historical(journal=None,heartbeat=None,preflight=None):
    out={"sources":[],"events":[],"warnings":[],"causal_attribution":"unresolved"}
    if journal:
        rows,bad=load_jsonl(journal)
        out["sources"].append(digest(journal))
        out["events"].extend(journal_events(rows))
        if bad:out["warnings"].append(dict(source=str(journal),malformed_lines=bad))
    if heartbeat:
        rows,bad=load_jsonl(heartbeat)
        out["sources"].append(digest(heartbeat))
        boot=None
        if preflight:
            out["sources"].append(digest(preflight))
            boot=json.loads(preflight.read_text()).get("original_boot_id")
        if not boot:out["warnings"].append("heartbeat boot identity unavailable")
        out["events"].extend(heartbeat_events(rows,boot))
        if bad:out["warnings"].append(dict(source=str(heartbeat),malformed_lines=bad))
    return out
