#!/usr/bin/env python3
"""Process-scoped residual-risk TopK admission after the exact successful probe.

Never clear the ordinary blocked lease, never certify physical retirement.
Two explicitly bounded campaign scopes; reviewed requires original scope pass.
Only five already-defined non-withheld cases; no general GPU or training access.
"""
import argparse
import csv
import fcntl
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import gfx803_topk_display_qualification as q
import gfx803_topk_postfault_experiment as x

CASES=(2,3,6,7,8)
TIMEOUT=90
ACK="ACCEPT BOUNDED PATCHED TOPK CAMPAIGN; DISPLAY AND SYSTEM MAY HANG"
PROBE_HASHES={
    "diagnostic.json":"dd10a5d94db82680cd0312fc3f4463e499cc172ad1b32edb35380ddc001679c0",
    "probe-journal.json":"f158cdb63c63dc3dcaefdbca47ee1eefdad51790d5857e69ca00a79354f2ae83",
    "display-progress.json":"df34810561315e0a83016ff7a8de567cb3e8ebeb0998cddf7381d1124693ee8e",
}
LEASE_SHA="6612335346a4e0ec88dca0619b298b1ec87fc117db83cf7d2e4bb3b1b593c43f"
PROBE_MARKER_SHA="68f060b2475e8b7987a86a457a7ce510a1d98ba18afffa293ed5b2124ae8fc91"
PROBE_FINISH_SHA="90f147bb2d0436c6f387d7f8266eaf1450a2ef1f58e12ad6ac1928548ba15a46"

require=x.require
read=x.read

def marker_path(local,scope):
    require(scope in ("original","reviewed"),"unknown workload scope")
    return local.root/("postfault-topk-scope-"+scope+"-"+x.BOOT+".json")

def verify_probe(root,local):
    root=Path(root).resolve(strict=True)
    r=read(root/"experiment-result.json")
    require(r.get("schema")=="gfx803.same-boot-topk-experiment-result.v1"
        and r.get("status")=="empirical-pass" and r.get("boot_id")==x.BOOT
        and r.get("device")==x.DEVICE and r.get("case")==2
        and r.get("fresh_compute_demonstrated") is True
        and r.get("normal_lease_admitted") is False
        and r.get("physical_retirement_certified") is False
        and r.get("automatic_retry") is False
        and r.get("blocked_lease_sha256")==LEASE_SHA==q.sha(local.state)
        and r.get("one_shot_marker_sha256")==PROBE_MARKER_SHA==q.sha(local.root/x.MARKER)
        and q.sha(root/"prior-blocked-state.raw")==LEASE_SHA,
        "exact original successful probe and blocked lease required")
    for path,key in (("diagnostic.json","diagnostic_sha256"),
                     ("probe-journal.json","journal_sha256"),
                     ("display-progress.json","display_sha256")):
        require(q.sha(root/path)==PROBE_HASHES[path]==r[key],"probe bytes differ: "+path)
    finish=list((root/"runtime").glob("observer_*/finish.json"))
    require(len(finish)==1 and q.sha(finish[0])==PROBE_FINISH_SHA==r["observer_finish_sha256"],
        "original complete observer bytes required")
    f=read(finish[0]);d=read(root/"diagnostic.json");g=read(root/"display-progress.json")
    j=read(root/"probe-journal.json");e=read(root/"child-exit.json")
    require(f["host_observation_complete"] is True and not f["errors"] and f["boot_id"]==x.BOOT
        and d["pid"]==1102768 and e["pid"]==d["pid"] and e["returncode"]==0
        and not e["errors"] and e["primary"] is None
        and d["candidate_plan_sha256"]==x.CANDIDATE_PLAN and d["boot_id"]==x.BOOT
        and d["device"]==x.DEVICE and d["topk_calls"]==2
        and d["gpu_executed"] is True and d["row"]["case"]==2
        and d["row"]["values_ok"] is True and d["row"]["indices_ok"] is True
        and g["positive_during"] is True and g["positive_after"] is True
        and j["complete"] is True and not j["fault_lines"] and j["end_cursor"],
        "probe result is not complete")
    return q.sha(root/"experiment-result.json")

def validate_scope(p):
    require(p.get("schema")=="gfx803.topk-scoped-readmission-plan.v1"
        and p.get("scope") in ("original","reviewed")
        and p.get("boot_id")==x.BOOT and p.get("device")==x.DEVICE
        and p.get("blocked_lease_sha256")==LEASE_SHA
        and p.get("cases")==list(CASES) and p.get("warmup")==10
        and p.get("iterations")==50 and p.get("timeout")==TIMEOUT
        and p.get("normal_lease_admitted") is False
        and p.get("physical_retirement_certified") is False
        and p.get("gpu_executed") is False,"invalid scoped plan")
    require((p.get("reviewed_build") is not None)==(p["scope"]=="reviewed")
        and (p.get("original_scope") is not None)==(p["scope"]=="reviewed"),
        "reviewed scope requires original scope predecessor and build")
    return p

def row_ok(row,i):
    base=q.bench._base(i)
    require(all(str(row[k])==str(v) for k,v in base.items())
        and row.get("status")=="ok" and row.get("values_ok") is True
        and row.get("indices_ok") is True and row.get("sorted_ok") is True
        and row.get("torch")=="2.14.0+gitd70fd61" and row.get("hip")=="7.16.26385"
        and row.get("arch","").startswith("gfx803"),"case correctness or runtime identity")
    a=float(row["median_ms"]);b=float(row["min_ms"])
    require(math.isfinite(a) and math.isfinite(b) and 0<b<=a,"invalid timing")
    return row

def verify_scope_result(root,scope):
    root=Path(root).resolve(strict=True)
    r=read(root/"scope-result.json")
    p=validate_scope(read(root/"plan.json"))
    require(r["schema"]=="gfx803.topk-scoped-readmission-result.v1"
        and r["status"]=="scoped-pass" and r["scope"]==p["scope"]==scope
        and r["plan_sha256"]==q.sha(root/"plan.json")
        and r["blocked_lease_sha256"]==LEASE_SHA
        and r["normal_lease_admitted"] is False and r["physical_retirement_certified"] is False
        and r["automatic_retry"] is False and r["cases"]==list(CASES)
        and q.sha(root/"prior-blocked-state.raw")==LEASE_SHA
        and q.sha(root/"probe-result.json")==p["probe_sha256"]
        and q.sha(root/"scope-ticket.json")==r["marker_sha256"],
        "scoped result is not accepted")
    t=read(root/"scope-ticket.json")
    require(t["scope"]==scope and t["plan_sha256"]==r["plan_sha256"]
        and t["risk_acknowledgement"]==ACK and t["normal_lease_admitted"] is False,
        "scope ticket binding mismatch")
    f=root/"runtime"/("observer_"+r["observer_id"])/"finish.json"
    require(q.sha(f)==r["observer_finish_sha256"],"observer digest mismatch")
    z=read(f)
    require(z["host_observation_complete"] is True and not z["errors"]
        and z["boot_id"]==p["boot_id"] and z["campaign_sha256"]==r["plan_sha256"],
        "observer incomplete")
    require(q.sha(root/"observed.csv")==r["csv_sha256"],"CSV digest mismatch")
    with (root/"observed.csv").open(newline="") as fh:
        csv_rows=list(csv.DictReader(fh))
    require([int(v["case"]) for v in csv_rows]==list(CASES),"CSV scope mismatch")
    require([v["case"] for v in r["evidence"]]==list(CASES),"case evidence scope mismatch")
    rows={}
    for i,e,c in zip(CASES,r["evidence"],csv_rows):
        d=root/("case-%d"%i)
        for filename,key in (("diagnostic.json","diagnostic_sha256"),("display-progress.json","display_sha256"),
            ("journal.json","journal_sha256"),("exit.json","exit_sha256")):
            require(q.sha(d/filename)==e[key],"case evidence digest mismatch")
        a=read(d/"diagnostic.json");g=read(d/"display-progress.json")
        j=read(d/"journal.json");v=read(d/"exit.json")
        require(a["plan_sha256"]==r["plan_sha256"] and a["runtime"]==p["runtime"]
            and a["gpu_executed"] is True and a["physical_retirement_certified"] is False
            and a["pid"]==v["pid"] and v["returncode"]==0 and not v["errors"] and v["primary"] is None
            and g["positive_during"] is True and g["positive_after"] is True
            and j["complete"] is True and not j["fault_lines"],
            "case exit or observation not accepted")
        row=row_ok(a["row"],i)
        require(all(c[k]==str(v) for k,v in row.items()),"CSV and diagnostic disagree")
        rows[i]=row
    return p,rows

def runtime_for(a,original):
    r=original["runtime"]
    if a.scope=="original":
        require(a.build is None and a.original_scope is None,"original scope accepts no replacement wheel")
        x.verify_runtime(original,wheel=True)
        return r,None,None
    require(a.build and a.original_scope,"reviewed scope needs original bounded pass and exact build")
    from gfx803_topk_reviewed_delivery import verify_build,verify_overlay
    old,rows=verify_scope_result(a.original_scope,"original")
    require(old["runtime"]==r,"original scope runtime mismatch")
    b=verify_build(a.build)
    require(a.overlay is not None,"reviewed Nix overlay required")
    overlay=verify_overlay(a.overlay,b)
    new=q.runtime(r["hsa"]["path"],b["wheel_store"])
    require(new["python"]==r["python"] and new["hsa"]==r["hsa"] and new["kernel"]==r["kernel"]
        and all(new["environment"][k]==r["environment"][k] for k in r["environment"] if k!="PYTHONPATH")
        and new["torch_hip"]["path"]==str((overlay/"torch-site/torch/lib/libtorch_hip.so").resolve())
        and new["torch_hip"]["sha256"]==b["hip_member_sha256"]
        and new["wheel"]["sha256"]==b["wheel_sha256"],
        "reviewed runtime does not preserve original ROCm environment")
    return new,dict(path=str(a.build.resolve()),sha256=q.sha(a.build/"build-receipt.json"),
                    overlay=str(overlay)),dict(path=str(a.original_scope.resolve()),
                    sha256=q.sha(a.original_scope/"scope-result.json"))

def check_live(p,local,lease,display,*,wheel=False):
    digest,desktop,gap=x.check_state(local,lease,display,expected=LEASE_SHA)
    require(q.sha(local.state)==p["blocked_lease_sha256"],"original incident changed")
    r=p["runtime"]
    expected=r if wheel else dict(r,wheel=None)
    require(q.runtime(r["hsa"]["path"],r["wheel"]["path"] if wheel else None)==expected,
        "selected runtime changed")
    require(q.sha(__file__)==p["source_sha256"] and q.source_identity()==p["adapter_sources"],
        "source changed")
    return gap

def prepare(a,original,lease,display):
    local=lease.local_lease()
    with (local.root/"supervisor.lock").open("a") as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with local.lock(check=False):
            require(not marker_path(local,a.scope).exists(),"scope already consumed")
            probe_sha=verify_probe(a.probe,local)
            digest,desk,gap=x.check_state(local,lease,display,expected=LEASE_SHA)
            runtime,build,prior=runtime_for(a,original)
            if a.scope=="reviewed":
                require(marker_path(local,"original").is_file()
                    and q.sha(marker_path(local,"original"))==read(a.original_scope/"scope-result.json")["marker_sha256"],
                    "original bounded campaign marker not retained")
            p=dict(schema="gfx803.topk-scoped-readmission-plan.v1",scope=a.scope,
                boot_id=x.BOOT,device=x.DEVICE,blocked_lease_sha256=digest,
                candidate=str(a.candidate.resolve()),probe=str(a.probe.resolve()),probe_sha256=probe_sha,
                runtime=runtime,reviewed_build=build,original_scope=prior,
                source_sha256=q.sha(__file__),adapter_sources=q.source_identity(),
                cases=list(CASES),warmup=10,iterations=50,timeout=TIMEOUT,
                lila_root=original["lila_root"],normal_lease_admitted=False,
                physical_retirement_certified=False,gpu_executed=False)
            q.write_new(a.plan,validate_scope(p))
            print("plan_sha256="+q.sha(a.plan))

def child(a,p,lease,display):
    local=lease.local_lease()
    guard=local.root/"supervisor.lock"
    require(a.guard_fd is not None and os.path.samestat(os.fstat(a.guard_fd),guard.stat()),
        "inherited supervisor guard required")
    fcntl.flock(a.guard_fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    require(a.case in CASES,"fixed candidate cases only")
    with local.lock(check=False):
        t=read(marker_path(local,p["scope"]))
        require(t["schema"]=="gfx803.topk-scoped-ticket.v1" and t["parent_pid"]==os.getppid()
            and t["plan_sha256"]==a.plan_sha256 and t["risk_acknowledgement"]==ACK
            and Path(t["output"])/("case-%d"%a.case)==a.output.resolve(),
            "parent-owned scoped ticket required")
        ticket=a.output/"case-ticket.json"
        require(read(ticket)==dict(case=a.case,plan_sha256=a.plan_sha256,
            parent_pid=os.getppid()),"exact case ticket required")
        # A second process cannot reuse this child ticket, even after clean exit.
        q.write_new(a.output/"child-start.json",dict(pid=os.getpid(),case=a.case))
        check_live(p,local,lease,display)
        import torch
        q.check_mapped(p["runtime"])
        row=q.bench._base(a.case)
        row.update(q.bench._one(a.case,p["warmup"],p["iterations"]))
        # Original benchmark checked the value multiset. Independently check
        # the documented default sorted output with the same deterministic data.
        shape,k,dtype=q.bench.CASES[a.case]
        torch.manual_seed(0)
        cpu=torch.randn(shape,dtype=getattr(torch,dtype))
        values,indices=torch.topk(cpu.cuda(),k,dim=-1)
        torch.cuda.synchronize()
        expected=torch.topk(cpu.float(),k,dim=-1).values
        row["sorted_ok"]=bool(torch.equal(values.cpu().float(),expected))
        row["status"]="ok"
        row_ok(row,a.case)
        q.check_mapped(p["runtime"])
        q.write_new(a.output/"diagnostic.json",dict(pid=os.getpid(),row=row,
            plan_sha256=a.plan_sha256,runtime=p["runtime"],gpu_executed=True,
            physical_retirement_certified=False))

def execute(a,p,lease,observer,display):
    local=lease.local_lease()
    require(sys.stdin.isatty() and sys.stdout.isatty(),"interactive local operator terminal required")
    print("Five fixed patched cases, each in a fresh child. No normal lease clearance."
          " A GPU fault/hang may require cold power recovery. Save your work.")
    require(input("Type exactly: "+ACK+"\n> ")==ACK,"residual risk not accepted")
    root=a.output.resolve()
    root.mkdir(parents=True,exist_ok=False)
    # Preserve the exact plan bytes, including formatting.
    with (root/"plan.json").open("xb") as f:
        raw=a.plan.read_bytes()
        require(q.sha(a.plan)==a.plan_sha256,"plan changed")
        f.write(raw);f.flush();os.fsync(f.fileno())
    require(q.sha(root/"plan.json")==a.plan_sha256,"copied plan differs")
    marker=marker_path(local,p["scope"])
    obs=SimpleNamespace(output=root,gfx803_observer_root=q.ROOT,
        gfx803_observer_head=q.OBSERVER_HEAD,gfx803_observer_seconds=1080)
    evidence=[];rows=[]
    with (local.root/"supervisor.lock").open("a") as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        require(not marker.exists(),"scope already consumed")
        with observer.passive_observation(obs,a.plan_sha256):
            live=obs._gfx803_observer
            with local.lock(check=False):
                require(verify_probe(Path(p["probe"]),local)==p["probe_sha256"],"probe changed")
                original=x.check_candidate(Path(p["candidate"]))
                require(original["lila_root"]==p["lila_root"],"candidate owner changed")
                check_live(p,local,lease,display,wheel=True)
                if p["scope"]=="original":
                    require(original["runtime"]==p["runtime"],"original scoped runtime changed")
                if p["scope"]=="reviewed":
                    prior=Path(p["original_scope"]["path"])
                    old,old_rows=verify_scope_result(prior,"original")
                    require(old["runtime"]==original["runtime"]
                        and q.sha(prior/"scope-result.json")==p["original_scope"]["sha256"]
                        and q.sha(marker_path(local,"original"))==read(prior/"scope-result.json")["marker_sha256"],
                        "original scope predecessor changed")
                    from gfx803_topk_reviewed_delivery import verify_build,verify_overlay
                    build=Path(p["reviewed_build"]["path"])
                    b=verify_build(build);verify_overlay(p["reviewed_build"]["overlay"],b)
                    r=original["runtime"];new=p["runtime"]
                    require(new["python"]==r["python"] and new["hsa"]==r["hsa"] and new["kernel"]==r["kernel"]
                        and all(new["environment"][k]==r["environment"][k] for k in r["environment"] if k!="PYTHONPATH")
                        and new["torch_hip"]["path"]==str((Path(p["reviewed_build"]["overlay"])/"torch-site/torch/lib/libtorch_hip.so").resolve())
                        and new["torch_hip"]["sha256"]==b["hip_member_sha256"]
                        and q.sha(build/"build-receipt.json")==p["reviewed_build"]["sha256"]
                        and b["wheel_sha256"]==new["wheel"]["sha256"],
                        "reviewed build receipt changed")
                for src,dst in ((local.state,root/"prior-blocked-state.raw"),(Path(p["probe"])/"experiment-result.json",root/"probe-result.json")):
                    with dst.open("xb") as f:
                        f.write(src.read_bytes());f.flush();os.fsync(f.fileno())
                require(q.sha(root/"prior-blocked-state.raw")==LEASE_SHA and q.sha(root/"probe-result.json")==p["probe_sha256"],"prior evidence drift")
                q.write_new(marker,dict(schema="gfx803.topk-scoped-ticket.v1",
                    scope=p["scope"],parent_pid=os.getpid(),plan_sha256=a.plan_sha256,
                    output=str(root),risk_acknowledgement=ACK,normal_lease_admitted=False))
                fd=os.open(local.root,os.O_DIRECTORY)
                try:os.fsync(fd)
                finally:os.close(fd)
                with (root/"scope-ticket.json").open("xb") as f:
                    f.write(marker.read_bytes());f.flush();os.fsync(f.fileno())
            for i in CASES:
                out=root/("case-%d"%i);out.mkdir()
                monitor=display.DisplayProgress(x.DEVICE,out)
                with local.lock(check=False):
                    gap=check_live(p,local,lease,display)
                    monitor.before()
                    live.admit(TIMEOUT)
                    gap=x.check_state(local,lease,display,expected=LEASE_SHA)[2]
                    cursor=gap["end_cursor"]
                    q.write_new(out/"case-ticket.json",dict(case=i,plan_sha256=a.plan_sha256,parent_pid=os.getpid()))
                token=lease.SupervisionToken(local,guard,local.read()["attempt_id"],cursor)
                cmd=[sys.executable,str(Path(__file__).resolve()),"child","--plan",str(a.plan.resolve()),
                     "--plan-sha256",a.plan_sha256,"--output",str(out),"--case",str(i),
                     "--guard-fd",str(guard.fileno())]
                proc=token.spawn(cmd,cwd=q.ROOT)
                primary=None;errors=[]
                try:
                    rc=display.wait_observed(proc,monitor,live,TIMEOUT)
                    require(rc==0,"scoped child nonzero exit: "+str(rc))
                except BaseException as exc:primary=exc
                finally:
                    try:lease.terminate_bounded(proc,token,deadline_exceeded=isinstance(primary,subprocess.TimeoutExpired))
                    except BaseException as exc:errors.append(repr(exc))
                    try:monitor.finish()
                    except BaseException as exc:errors.append(repr(exc))
                    try:
                        journal=lease.kernel_since(cursor,include_rows=True)
                        q.write_new(out/"journal.json",journal)
                        require(journal["complete"] is True and not journal["fault_lines"],"new kernel fault")
                        live.admit(0)
                        x.idle_process_inventory()
                        require(q.sha(local.state)==LEASE_SHA,"blocked lease changed")
                    except BaseException as exc:errors.append(repr(exc))
                    q.write_new(out/"exit.json",dict(pid=proc.pid,returncode=proc.poll(),
                        primary=None if primary is None else repr(primary),errors=errors))
                if primary is not None:raise primary
                require(not errors,"incomplete scope: "+str(errors))
                d=read(out/"diagnostic.json");g=read(out/"display-progress.json")
                require(d["pid"]==proc.pid and d["plan_sha256"]==a.plan_sha256
                    and d["runtime"]==p["runtime"] and g["positive_during"] is True
                    and g["positive_after"] is True,"missing case evidence")
                rows.append(row_ok(d["row"],i))
                evidence.append(dict(case=i,diagnostic_sha256=q.sha(out/"diagnostic.json"),
                    display_sha256=q.sha(out/"display-progress.json"),journal_sha256=q.sha(out/"journal.json"),
                    exit_sha256=q.sha(out/"exit.json")))
                # Preserve sorted_ok in addition to the historical benchmark fields.
                with (root/"observed.csv.partial").open("w",newline="") as f:
                    writer=csv.DictWriter(f,fieldnames=(*q.bench.FIELDS,"sorted_ok"))
                    writer.writeheader();writer.writerows(rows);f.flush();os.fsync(f.fileno())
                os.replace(root/"observed.csv.partial",root/"observed.csv")
        finish=root/"runtime"/("observer_"+live.id)/"finish.json"
        f=read(finish)
        require(f["host_observation_complete"] is True and not f["errors"],"observer incomplete")
        with local.lock(check=False):
            x.check_state(local,lease,display,expected=LEASE_SHA)
            result=dict(schema="gfx803.topk-scoped-readmission-result.v1",status="scoped-pass",
                scope=p["scope"],plan_sha256=a.plan_sha256,blocked_lease_sha256=LEASE_SHA,
                marker_sha256=q.sha(marker),cases=list(CASES),evidence=evidence,
                observer_id=live.id,observer_finish_sha256=q.sha(finish),
                csv_sha256=q.sha(root/"observed.csv"),normal_lease_admitted=False,
                physical_retirement_certified=False,automatic_retry=False)
            q.write_new(root/"scope-result.json",result)
            verify_scope_result(root,p["scope"])
            print(json.dumps(result,indent=2))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=("prepare","execute","child"))
    p.add_argument("--scope",choices=("original","reviewed"))
    p.add_argument("--candidate",type=Path);p.add_argument("--probe",type=Path)
    p.add_argument("--build",type=Path);p.add_argument("--overlay",type=Path)
    p.add_argument("--original-scope",type=Path)
    p.add_argument("--plan",type=Path,required=True);p.add_argument("--plan-sha256")
    p.add_argument("--output",type=Path);p.add_argument("--case",type=int);p.add_argument("--guard-fd",type=int)
    a=p.parse_args()
    if a.action=="prepare":
        require(a.scope and a.candidate and a.probe and a.guard_fd is None,"prepare inputs required")
        original=x.check_candidate(a.candidate)
        lease,observer,display=q.owners(original["lila_root"])
        prepare(a,original,lease,display)
        return
    require(a.output and a.plan_sha256 and q.sha(a.plan)==a.plan_sha256,"sealed plan required")
    plan=validate_scope(read(a.plan))
    lease,observer,display=q.owners(plan["lila_root"])
    if a.action=="child":child(a,plan,lease,display)
    else:
        require(a.guard_fd is None and a.case is None,"child fields parent-owned")
        execute(a,plan,lease,observer,display)

if __name__=="__main__":main()
