#!/usr/bin/env python3
"""One-shot residual-risk compute experiment, NOT normal recovery admission.

The specific December 14 blocked lease stays blocked, including on success.
Reuse the original accepted candidate and passive observers. No replay of
the unpatched control, no reset, no full benchmark or training. All ordinary
lease gates and physical recovery authority remain unchanged.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import gfx803_topk_display_qualification as q

BOOT = "3d4da2d4-d328-475a-afe7-086738b6740f"
DEVICE = "0000:01:00.0"
PID = 988320
CANDIDATE_PLAN = "8bb89f08d911c28c5146aeb0328e04371c873d08a921bdd8040c5fdfeaa82db0"
CANDIDATE_CSV = "091899600e7c186f7741b0aed93c63e9c4d545e360b59851fb379c6774893ded"
CONTROL_PLAN = "978ae57e591e37d30bc4f1a03e498b8d3d8e8efa519ab07e16e47f247a46d240"
CASE = 2
TIMEOUT = 90
ACK = "ACCEPT ONE PATCHED COMPUTE PROBE; DISPLAY AND SYSTEM MAY HANG"
MARKER = "postfault-topk-one-shot-" + BOOT + ".json"
DESKTOP = dict(session="1",pid="1965",generation="2384",device=DEVICE,
    counter_reader="sudo:a6401790c7c25f06138709a6f48902acad18e6d02339752975edd105f141a168",
    counters={"8":244618710352},monotonic_ns=49179061329569)

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def read(path):
    return json.loads(Path(path).read_bytes())

def prior_fault(row):
    require(row.get("status")=="blocked" and row.get("boot_id")==BOOT
        and row.get("device")==DEVICE and row.get("pid")==PID
        and row.get("case")==5 and row.get("plan_sha256")==CONTROL_PLAN
        and row.get("exit_returncode")==-6 and row.get("exit_observed_ns")
        and row.get("physical_retirement_certified") is False,
        "exact original blocked control incident required")
    j=row.get("kernel_observation") or {}
    require(j.get("complete") is True and j.get("observer_session_id") and j.get("end_cursor"),
        "complete original parent journal observation required")
    lines=[x.get("MESSAGE","") if isinstance(x,dict) else str(x) for x in j.get("fault_lines",[])]
    require(any("GPU fault detected: 146 0x0000480c" in x and DEVICE in x for x in lines)
        and any("VM fault (0x0c, vmid 8, pasid 102) at page 0" in x and DEVICE in x for x in lines)
        and all(DEVICE in x and ("GPU fault detected: 146 0x0000480c" in x
             or "VM fault (0x0c, vmid 8, pasid 102) at page 0" in x) for x in lines),
        "unrecognized or additional historical fault pattern")
    return j

def idle_process_inventory(proc=Path("/proc"),kfd=Path("/sys/class/kfd/kfd/proc")):
    require(not (proc/str(PID)).exists(), "original faulting PID still exists")
    require(kfd.is_dir() and not list(kfd.iterdir()), "KFD inventory unavailable or nonempty")

def check_candidate(root):
    receipt=read(root/"accepted.json")
    require(q.sha(root/"plan.json")==CANDIDATE_PLAN
        and receipt.get("plan_sha256")==CANDIDATE_PLAN
        and q.sha(root/"observed.csv")==CANDIDATE_CSV==receipt.get("csv_sha256"),
        "original successful candidate bytes required")
    plan=read(root/"plan.json")
    require(plan==receipt.get("plan") and receipt.get("schema")=="gfx803.topk-display-accepted.v1"
        and plan["boot_id"]==BOOT and plan["device"]==DEVICE and plan["arm"]=="candidate"
        and plan["cases"]==receipt["cases"]==[3,5,6,7,8,2]
        and plan["lila_head"]==q.LILA_HEAD and plan["observer_head"]==q.OBSERVER_HEAD
        and plan["runtime"]["wheel"]["sha256"]==q.ORIGINAL_WHEEL
        and receipt["physical_retirement_certified"] is False,
        "original accepted candidate scope required")
    finish=root/"runtime"/("observer_"+receipt["observer_id"])/"finish.json"
    f=read(finish)
    require(q.sha(finish)==receipt["observer_finish_sha256"]
        and f["host_observation_complete"] is True and not f["errors"] and f["boot_id"]==BOOT,
        "original candidate observer evidence required")
    ev=[e for e in receipt["case_evidence"] if e["case"]==CASE]
    require(len(ev)==1,"original known passing case required")
    diag=root/("case-%d"%CASE)/"diagnostic.json"
    g=root/("case-%d"%CASE)/"display-progress.json"
    d=read(diag);v=read(g)
    require(q.sha(diag)==ev[0]["diagnostic_sha256"] and q.sha(g)==ev[0]["display_sha256"]
        and d["plan_sha256"]==CANDIDATE_PLAN and d["runtime"]==plan["runtime"]
        and d["row"]["case"]==CASE and d["row"]["status"]=="ok"
        and d["row"]["values_ok"] is True and d["row"]["indices_ok"] is True
        and v["positive_during"] is True and v["positive_after"] is True,
        "original case correctness and display evidence required")
    return plan

def verify_runtime(p, *, wheel):
    r=p["runtime"]
    expected=r if wheel else dict(r,wheel=None)
    require(q.runtime(r["hsa"]["path"],r["wheel"]["path"] if wheel else None)==expected,
            "original selected runtime required")

def check_state(local,lease,display,*,expected=None):
    require(local.boot_id==BOOT and local.device==DEVICE and lease.boot()==BOOT,
            "specific unchanged incident boot and device required")
    require(not list(local.root.glob("supervisor-fault-*.json")),
            "unresolved supervisor fault prevents experiment")
    row=local.read()
    require(isinstance(row,dict),"missing incident state")
    j=prior_fault(row)
    local._verify_boot_receipt(row)
    digest=q.sha(local.state)
    require(expected is None or digest==expected,"original incident state changed")
    idle_process_inventory()
    current=display.snapshot(DEVICE)
    require(display.delta(DESKTOP,current)>0,"same KWin client has no further progress")
    gap=lease.kernel_since(j["end_cursor"],include_rows=True)
    require(gap["complete"] is True and not gap["fault_lines"],
            "additional observed GPU fault/reset prevents experiment")
    return digest,current,gap

def inspect(a,p,lease,display):
    local=lease.local_lease()
    require(not (local.root/MARKER).exists(),"one-shot already consumed")
    with local.lock(check=False):
        digest,desktop,gap=check_state(local,lease,display)
    verify_runtime(p,wheel=True)
    return dict(schema="gfx803.same-boot-topk-experiment-plan.v1",boot_id=BOOT,device=DEVICE,
        blocked_lease_sha256=digest,candidate_plan_sha256=CANDIDATE_PLAN,
        case=CASE,warmup=0,timed_iterations=1,topk_calls=2,timeout=TIMEOUT,
        desktop=desktop,additional_faults=len(gap["fault_lines"]),gpu_executed=False,
        normal_lease_admitted=False,physical_retirement_certified=False,
        residual_risk_operator_accepted=False)

def child(a,p,lease,display):
    local=lease.local_lease()
    guard=local.root/"supervisor.lock"
    require(a.guard_fd is not None and os.path.samestat(os.fstat(a.guard_fd),guard.stat()),
            "inherited experiment supervisor guard required")
    fcntl.flock(a.guard_fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    with local.lock(check=False):
        ticket=read(local.root/MARKER)
        require(ticket["schema"]=="gfx803.same-boot-topk-experiment.v1"
            and ticket["status"]=="armed" and ticket["parent_pid"]==os.getppid()
            and ticket["output"]==str(a.output.resolve())
            and ticket["candidate_plan_sha256"]==CANDIDATE_PLAN
            and ticket["source_sha256"]==q.sha(__file__)
            and ticket["case"]==CASE and ticket["risk_acknowledgement"]==ACK,
            "specific parent-owned one-shot experiment ticket required")
        check_state(local,lease,display,expected=ticket["blocked_lease_sha256"])
        verify_runtime(p,wheel=False)
        # Only this exact known-passing case, no input or iteration override.
        # The normal lease remains blocked; this is not device_session().
        import torch
        q.check_mapped(p["runtime"])
        row=q.bench._base(CASE)
        row.update(q.bench._one(CASE,0,1))
        torch.cuda.synchronize()
        q.check_mapped(p["runtime"])
        require(row["values_ok"] is True and row["indices_ok"] is True,
                "patched probe correctness failed")
        q.write_new(a.output/"diagnostic.json",dict(row=row,pid=os.getpid(),
            candidate_plan_sha256=CANDIDATE_PLAN,boot_id=BOOT,device=DEVICE,
            topk_calls=2,gpu_executed=True,physical_retirement_certified=False,
            normal_lease_admitted=False))

def execute(a,p,lease,observer,display):
    require(a.guard_fd is None,"child guard is parent-only")
    plan=inspect(a,p,lease,display)
    require(sys.stdin.isatty() and sys.stdout.isatty(),
        "interactive local operator terminal required")
    print("One fresh compute experiment after a real VM fault. The GPU may wedge,"
          " requiring a cold power cycle; save your work first. No ordinary admission.")
    require(input("Type exactly: "+ACK+"\n> ")==ACK,"operator did not accept residual risk")
    a.output=a.output.resolve()
    a.output.mkdir(parents=True,exist_ok=False)
    q.write_new(a.output/"plan.json",plan)
    local=lease.local_lease()
    marker=local.root/MARKER
    obs=SimpleNamespace(output=a.output,gfx803_observer_root=q.ROOT,
        gfx803_observer_head=q.OBSERVER_HEAD,gfx803_observer_seconds=330)
    with (local.root/"supervisor.lock").open("a") as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        require(not marker.exists(),"one-shot already consumed")
        with observer.passive_observation(obs,q.sha(a.output/"plan.json")):
            live=obs._gfx803_observer
            monitor=display.DisplayProgress(DEVICE,a.output)
            with local.lock(check=False):
                digest,desktop,gap=check_state(local,lease,display,
                    expected=plan["blocked_lease_sha256"])
                verify_runtime(p,wheel=True)
                monitor.before()
                live.admit(TIMEOUT)
                digest,desktop,gap=check_state(local,lease,display,expected=digest)
                q.write_new(a.output/"prior-blocked-state.json",local.read())
                with (a.output/"prior-blocked-state.raw").open("xb") as f:
                    raw=local.state.read_bytes()
                    f.write(raw);f.flush();os.fsync(f.fileno())
                require(q.sha(a.output/"prior-blocked-state.raw")==digest,
                    "incident state changed during archive")
                q.write_new(a.output/"prior-journal-gap.json",gap)
                ticket=dict(schema="gfx803.same-boot-topk-experiment.v1",status="armed",
                    boot_id=BOOT,device=DEVICE,parent_pid=os.getpid(),
                    output=str(a.output),candidate_plan_sha256=CANDIDATE_PLAN,
                    blocked_lease_sha256=digest,source_sha256=q.sha(__file__),
                    case=CASE,risk_acknowledgement=ACK,
                    physical_retirement_certified=False,normal_lease_admitted=False)
                # Durable one-shot consumption before any child can open HIP.
                q.write_new(marker,ticket)
                fd=os.open(local.root,os.O_DIRECTORY)
                try:os.fsync(fd)
                finally:os.close(fd)
                cursor=gap["end_cursor"]
            token=lease.SupervisionToken(local,guard,local.read()["attempt_id"],cursor)
            cmd=[sys.executable,str(Path(__file__).resolve()),"child",
                 "--candidate",str(a.candidate.resolve()),"--output",str(a.output),
                 "--guard-fd",str(guard.fileno())]
            proc=token.spawn(cmd,cwd=q.ROOT)
            primary=None
            errors=[]
            try:
                rc=display.wait_observed(proc,monitor,live,TIMEOUT)
                require(rc==0,"patched probe nonzero exit: "+str(rc))
            except BaseException as exc:
                primary=exc
            finally:
                try:lease.terminate_bounded(proc,token,
                    deadline_exceeded=isinstance(primary,subprocess.TimeoutExpired))
                except BaseException as exc:errors.append(repr(exc))
                try:monitor.finish()
                except BaseException as exc:errors.append(repr(exc))
                try:
                    journal=lease.kernel_since(cursor,include_rows=True)
                    q.write_new(a.output/"probe-journal.json",journal)
                    require(journal["complete"] is True and not journal["fault_lines"],
                        "probe kernel fault or incomplete journal")
                    live.admit(0)
                except BaseException as exc:errors.append(repr(exc))
                try:
                    idle_process_inventory()
                    require(q.sha(local.state)==digest,"original lease changed")
                except BaseException as exc:errors.append(repr(exc))
                q.write_new(a.output/"child-exit.json",dict(pid=proc.pid,
                    returncode=proc.poll(),primary=None if primary is None else repr(primary),
                    errors=errors,normal_lease_admitted=False,physical_retirement_certified=False))
            if primary is not None:raise primary
            require(not errors,"incomplete or faulted probe: "+str(errors))
        finish=a.output/"runtime"/("observer_"+live.id)/"finish.json"
        f=read(finish)
        d=read(a.output/"diagnostic.json")
        g=read(a.output/"display-progress.json")
        require(f["host_observation_complete"] is True and not f["errors"]
            and f["boot_id"]==BOOT and d["pid"]==proc.pid
            and d["row"]["values_ok"] is True and d["row"]["indices_ok"] is True
            and g["positive_during"] is True and g["positive_after"] is True,
            "complete empirical result required")
        with local.lock(check=False):
            check_state(local,lease,display,expected=digest)
            result=dict(schema="gfx803.same-boot-topk-experiment-result.v1",
                status="empirical-pass",boot_id=BOOT,device=DEVICE,case=CASE,
                blocked_lease_sha256=digest,one_shot_marker_sha256=q.sha(marker),
                diagnostic_sha256=q.sha(a.output/"diagnostic.json"),
                observer_finish_sha256=q.sha(finish),
                journal_sha256=q.sha(a.output/"probe-journal.json"),
                display_sha256=q.sha(a.output/"display-progress.json"),
                fresh_compute_demonstrated=True,normal_lease_admitted=False,
                physical_retirement_certified=False,automatic_retry=False)
            q.write_new(a.output/"experiment-result.json",result)
            print(json.dumps(result,indent=2))

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("action",choices=("inspect","execute","child"))
    a.add_argument("--candidate",type=Path,required=True)
    a.add_argument("--output",type=Path)
    a.add_argument("--guard-fd",type=int)
    a=a.parse_args()
    p=check_candidate(a.candidate)
    lease,observer,display=q.owners(p["lila_root"])
    if a.action=="inspect":
        require(a.guard_fd is None,"no guard for inspection")
        print(json.dumps(inspect(a,p,lease,display),indent=2))
    else:
        require(a.output is not None,"fresh output required")
        if a.action=="child":child(a,p,lease,display)
        else:execute(a,p,lease,observer,display)

if __name__=="__main__":
    main()
