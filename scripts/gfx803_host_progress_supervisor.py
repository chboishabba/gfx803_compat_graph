#!/usr/bin/env python3
"""Bounded CPU-only observer supervisor; never launches a GPU worker."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

def supervise(cmd,timeout):
    if not 1<=timeout<=120:raise ValueError("timeout cap")
    start=time.monotonic_ns()
    p=subprocess.Popen(cmd,start_new_session=True)
    try:
        rc=p.wait(timeout=timeout)
        return dict(status="returned",returncode=rc,elapsed_ns=time.monotonic_ns()-start)
    except subprocess.TimeoutExpired:
        p.kill()
        # A task in uninterruptible sleep may not exit after SIGKILL.
        try:p.wait(timeout=2)
        except subprocess.TimeoutExpired:pass
        return dict(status="timeout",returncode=p.poll(),pid=p.pid,
                    elapsed_ns=time.monotonic_ns()-start,
                    note="collector timeout is not host/GPU nonprogress proof")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--seconds",type=int,default=10)
    a=p.parse_args()
    if not 1<=a.seconds<=90:p.error("capture cap 90 seconds")
    a.out.mkdir()
    script=Path(__file__).with_name("gfx803_host_progress.py")
    result=supervise([sys.executable,str(script),"--output",str(a.out/"host.jsonl"),
        "--seconds",str(a.seconds)],a.seconds+20)
    with (a.out/"supervisor.json").open("x") as f:json.dump(result,f,indent=2)
    return 0 if result["status"]=="returned" and result["returncode"]==0 else 2
if __name__=="__main__":sys.exit(main())
