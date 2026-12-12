#!/usr/bin/env python3
"""Bounded passive Linux host telemetry. No GPU access, subprocesses or tracing."""
import argparse
import json
import os
from pathlib import Path
import queue
import threading
import time

def read(root, name):
    try:
        return (root/name).read_text(errors="replace")
    except OSError:
        return None

def counters(raw):
    out={}
    for line in (raw or "").splitlines():
        parts=line.split()
        if parts and all(v.isdigit() for v in parts[1:]) and len(parts)>1:
            out[parts[0]]=[int(v) for v in parts[1:]]
    return out

def task(root,tid):
    raw=read(root,f"{tid}/stat")
    if raw is None:return None
    tail=raw.rsplit(")",1)[-1].split()
    if len(tail)<20:return None
    try:
        start=int(tail[19])
        sched=read(root,f"{tid}/schedstat")
        status=read(root,f"{tid}/status")
        end=read(root,f"{tid}/stat")
        if end is None or int(end.rsplit(")",1)[-1].split()[19])!=start:return None
        return dict(tid=tid,start_ticks=start,state=tail[0],
                    schedstat=[int(x) for x in sched.split()] if sched else None,
                    allowed=[x for x in (status or "").splitlines() if x.startswith("Cpus_allowed_list:")],
                    wchan=read(root,f"{tid}/wchan"))
    except (ValueError,IndexError):return None

def snapshot(root,tids):
    start=time.monotonic_ns()
    wall=time.time_ns()
    wall_after=time.monotonic_ns()
    names=("stat","pressure/cpu","pressure/memory","pressure/io","vmstat",
           "interrupts","softirqs","loadavg","meminfo")
    raw={n:read(root,n) for n in names}
    tasks=[task(root,t) for t in tids]
    return dict(event="host_sample",monotonic_ns=start,end_ns=time.monotonic_ns(),
                realtime_ns=wall,realtime_anchor_lo_ns=start,realtime_anchor_hi_ns=wall_after,boot_id=(read(root,"sys/kernel/random/boot_id") or "").strip(),
                raw=raw,tasks=tasks,missing=[n for n,v in raw.items() if v is None])

def collect(path,seconds,interval,tids,root=Path("/proc"),stop_file=None):
    if not 1<=seconds<=3600 or not .2<=interval<=10 or len(tids)>64:
        raise ValueError("bounded sampling only")
    # Exclusive local file; caller must choose local storage, not NFS.
    q=queue.Queue(maxsize=32)
    errors=[]
    dropped=0
    stop=threading.Event()
    def writer(fp):
        try:
            while not stop.is_set() or not q.empty():
                try:item=q.get(timeout=.1)
                except queue.Empty:continue
                fp.write(json.dumps(item,separators=(",",":"))+"\n")
                fp.flush()
        except OSError as exc:
            errors.append(str(exc))
    with path.open("x",encoding="utf-8") as fp:
        th=threading.Thread(target=writer,args=(fp,),daemon=True)
        th.start()
        deadline=time.monotonic()+seconds
        target=time.monotonic()
        seq=0
        try:
            while time.monotonic()<deadline and not errors and (stop_file is None or not stop_file.exists()):
                s=snapshot(root,tids)
                s.update(seq=seq,scheduled_ns=int(target*1e9),dropped_before=dropped)
                try:q.put_nowait(s)
                except queue.Full:dropped+=1
                seq+=1
                target+=interval
                now=time.monotonic()
                if target<now:target=now
                stop.wait(max(0,min(target,deadline)-now))
        finally:
            stop.set()
            th.join()
        if errors:raise OSError(errors[0])
        fp.write(json.dumps(dict(event="host_capture_end",samples_attempted=seq,dropped=dropped))+"\n")
        fp.flush()
        os.fsync(fp.fileno())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--seconds",type=float,default=30)
    p.add_argument("--interval",type=float,default=1)
    p.add_argument("--tid",type=int,action="append",default=[])
    p.add_argument("--stop-file",type=Path)
    a=p.parse_args()
    if any(t<=0 for t in a.tid):p.error("positive TIDs required")
    collect(a.output,a.seconds,a.interval,a.tid,stop_file=a.stop_file)

if __name__=="__main__":main()
