#!/usr/bin/env python3
"""Single-arm supervision; dry by default. No automatic replay or reset."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import threading
from gfx803_durable_stream import record
from gfx803_memory_progress import comparison_plan, audit_gpu
from gfx803_memory_runtime import pci_identity
from gfx803_repro_bundle import close_capture


def samples(path):
    try:
        lines=path.read_text().splitlines()
    except OSError:return []
    out=[]
    for line in lines:
        try:e=json.loads(line)
        except ValueError:continue
        if isinstance(e,dict):out.append(e)
    return out


def wait_until(predicate,deadline):
    while time.monotonic()<deadline:
        if predicate():return True
        time.sleep(.05)
    return bool(predicate())


def stop_process(p):
    if p is None:return None
    if p.poll() is None:
        try:os.killpg(p.pid,signal.SIGKILL)
        except ProcessLookupError:pass
        try:p.wait(timeout=2)
        except subprocess.TimeoutExpired:pass
    return p.poll()


def observe(command,out,timeout=75,kernel_journal=False,arm_name=None):
    """CPU supervisor. CLI constructs only the fixed armed GPU worker command."""
    if type(timeout) is not int or not 1<=timeout<=75:raise ValueError("worker cap 75s")
    out.mkdir()
    host=out/"host.jsonl"; stop=out/"stop-observer"
    observer=Path(__file__).with_name("gfx803_host_progress.py")
    boot=Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    report=dict(status="observer_not_ready",boot_id=boot,observer_coverage=False,arm_name=arm_name)
    obs=worker=journal=None
    journal_thread=None
    journal_errors=[]
    def write_journal():
        try:record(journal.stdout,out/"kernel.jsonl",echo=False)
        except Exception as exc:journal_errors.append(str(exc))
    def checkpoint():
        tmp=out/"supervisor.tmp"
        with tmp.open("w") as f:
            json.dump(report,f,indent=2);f.flush();os.fsync(f.fileno())
        os.replace(tmp,out/"supervisor.json")
        fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    checkpoint()
    try:
        if kernel_journal:
            check=subprocess.run(["journalctl","-k","-b","-n","1","--no-pager","-o","json"],capture_output=True,text=True,timeout=5)
            if check.returncode or not any(line.startswith("{") for line in check.stdout.splitlines()):
                raise ValueError("kernel journal unavailable; refuse blind run")
            journal=subprocess.Popen(["journalctl","-k","-b","-f","-n","1","--no-pager","-o","json"],stdout=subprocess.PIPE,text=True,start_new_session=True)
            journal_thread=threading.Thread(target=write_journal,daemon=True)
            journal_thread.start()
            if not wait_until(lambda:bool(samples(out/"kernel.jsonl")),time.monotonic()+5) or journal.poll() is not None or journal_errors:
                raise ValueError("kernel journal follower not ready")
        obs=subprocess.Popen([sys.executable,str(observer),"--output",str(host),
            "--seconds",str(timeout+10),"--interval","0.5","--stop-file",str(stop)],start_new_session=True)
        def has_sample(after=0):
            return any(e.get("event")=="host_sample" and e.get("boot_id")==boot and
                       type(e.get("monotonic_ns")) is int and e["monotonic_ns"]>=after for e in samples(host))
        if wait_until(has_sample,time.monotonic()+5) and obs.poll() is None:
            report["worker_start_ns"]=time.monotonic_ns()
            report["status"]="interrupted_or_running"
            checkpoint()
            worker=subprocess.Popen(command,start_new_session=True)
            report["worker_pid"]=worker.pid
            checkpoint()
            try:
                report["worker_rc"]=worker.wait(timeout=timeout)
                report["status"]="worker_returned"
            except subprocess.TimeoutExpired:
                report["status"]="worker_timeout"
                report["worker_rc"]=stop_process(worker)
            report["worker_end_ns"]=time.monotonic_ns()
            report["observer_coverage"]=wait_until(lambda:has_sample(report["worker_end_ns"]),time.monotonic()+2)
    finally:
        stop.touch()
        if worker is not None and worker.poll() is None:stop_process(worker)
        if obs is not None:
            try:obs.wait(timeout=3)
            except subprocess.TimeoutExpired:stop_process(obs)
            report["observer_rc"]=obs.poll()
        rows=samples(host)
        footer=rows[-1] if rows else {}
        report["observer_coverage"]=bool(report["observer_coverage"] and report.get("observer_rc")==0 and
            footer.get("event")=="host_capture_end" and footer.get("dropped")==0)
        report["note"]="Timeout is not hardware nonprogress proof; kill may not terminate a blocked kernel task."
        if journal is not None:
            report["kernel_follower_alive_at_end"]=journal.poll() is None
            stop_process(journal)
            if journal_thread is not None:journal_thread.join(timeout=2)
            report["kernel_writer_drained"]=bool(journal_thread is not None and not journal_thread.is_alive() and not journal_errors)
            report["kernel_writer_errors"]=journal_errors
        checkpoint()
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--arm-name",choices=comparison_plan()["arms"])
    p.add_argument("--postmortem",action="store_true")
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--runtime-manifest",type=Path)
    p.add_argument("--pci-bdf")
    p.add_argument("--arm",action="store_true")
    p.add_argument("--accept-display-risk",action="store_true")
    a=p.parse_args()
    if a.postmortem:
        if a.arm or a.arm_name:p.error("postmortem is offline only")
        report=json.loads((a.output/"supervisor.json").read_text())
        result=close_capture(a.output,report)
        print(json.dumps(result,indent=2));return 0
    if not a.arm_name:p.error("arm name required")
    conf=comparison_plan()["arms"][a.arm_name]
    if not a.arm:
        print(json.dumps(dict(arm=a.arm_name,configuration=conf,auto_execute=False),indent=2));return 0
    if not a.runtime_manifest or not a.pci_bdf:p.error("runtime manifest and PCI BDF required")
    if not sys.stdin.isatty():p.error("interactive independent hardware acknowledgement required")
    pci_identity(a.pci_bdf,allow_display=a.accept_display_risk)
    worker=Path(__file__).with_name("gfx803_memory_progress_gpu.py")
    command=[sys.executable,str(worker),"--arm","--lane",conf["lane"],"--size",str(conf["size"]),
        "--iterations",str(conf["iterations"]),"--output",str(a.output/"memory.jsonl"),
        "--runtime-manifest",str(a.runtime_manifest),"--pci-bdf",a.pci_bdf]
    command.extend("--"+k for k in ("pinned","renew","nonblocking") if conf[k])
    if a.accept_display_risk:command.append("--accept-display-risk")
    report=observe(command,a.output,kernel_journal=True,arm_name=a.arm_name)
    result=close_capture(a.output,report)
    for name,value in (("audit",result["audit"]),("correlation",result["correlation"]),("closure",result)):
        with (a.output/(name+".json")).open("x") as f:
            json.dump(value,f,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
    return 0 if result["status"]=="finite_observation_complete" else 2

if __name__=="__main__":sys.exit(main())
