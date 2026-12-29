#!/usr/bin/env python3
"""Read-only audit of retained step63 refusal; never requalifies a lease."""
import argparse
import hashlib
import json
import math
from pathlib import Path

PLAN = "0d2770e541458e0bacc1df66eda1234c3fd7490fe2e3c1d4af2794c9d2397e69"
HEAD = "055565a555f4017b0bb6499cecb813707f3a7d1e"
BOOT = "84a41ff2-4eab-4a01-8df0-8360affdc1fc"
HIP, NATIVE = 519248, 519582


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def need(ok, message):
    if not ok:
        raise ValueError(message)


def audit(root, log, lease_path):
    root = root.resolve(strict=True)
    plan_path = root / "plan.json"
    need(sha(plan_path) == PLAN, "exact failed plan")
    plan = json.loads(plan_path.read_bytes())
    need(plan["source_head"] == HEAD and plan["steps"] == [8, 96], "exact source and horizon")
    lease_raw = lease_path.read_bytes()
    state = json.loads(lease_raw)
    ko = state["kernel_observation"]
    group = ko["process_group_observation"]
    need(state["status"] == "blocked" and state["source_head"] == HEAD
         and state["boot_id"] == BOOT and state["pid"] == HIP
         and state["output"] == str(root / "uninterrupted")
         and state["exit_returncode"] == 1 and state["error_type"] == "ValueError"
         and group["pgid"] == HIP and group["leader_reaped"] is True
         and group["group_absent"] is True, "exact retained blocked attempt")
    rows, evals, pending, tail, failures = [], [], {}, [], []
    evaluation = None
    for line in log.open(errors="replace"):
        if "resident update refused at step=63" in line or "exact registered baseline and committed banks" in line:
            failures.append(line.strip()[:8000])
        try:
            q = json.loads(line)
        except ValueError:
            continue
        if not isinstance(q, dict):
            continue
        if type(q.get("step")) is int and "target_tokens" in q and "seconds" in q and "row_indices" in q and "schema" not in q:
            rows.append(q)
        if q.get("schema") != "x369.stage.v1" or q.get("pid") not in (HIP, NATIVE):
            continue
        stage, event = q.get("stage"), q.get("event")
        if q["pid"] == NATIVE:
            if stage == "vulkan.evaluation":
                if event == "begin":
                    need(evaluation is None, "nested native evaluation")
                    evaluation = dict(start_ns=q["monotonic_ns"], span_id=q["span_id"], segments=[])
                elif event in ("end", "error"):
                    need(evaluation is not None and evaluation["span_id"] == q["span_id"], "native evaluation span identity")
                    evaluation.update(end_ns=q["monotonic_ns"], outcome=event)
                    evals.append(evaluation)
                    evaluation = None
            elif stage == "vulkan.segment_receipt" and event == "observed" and evaluation is not None:
                evaluation["segments"].append({k:q[k] for k in ("segment","submit_to_fence_seconds","dispatches","upload_bytes","download_bytes")})
        if stage in ("learning.update","learning.consumer_cut","pytorch.source_evaluation","vulkan.evaluation","vulkan.objective_route_readback","vulkan.retained_route_refusal","vulkan.resident_close","vulkan.handles.close","handles.close"):
            tail.append({k:q[k] for k in ("pid","step","stage","event","monotonic_ns","span_id","error_type") if k in q})
    need([r["step"] for r in rows] == list(range(9,63)), "exact completed update prefix")
    need(sum(r["target_tokens"] for r in rows)==217728, "exact token prefix")
    need(failures, "step63 refusal not found in retained log")
    need(all(math.isfinite(r["seconds"]) and r["seconds"]>0 for r in rows), "finite timings")
    def summary(e):
        segments=e["segments"]
        return {k:v for k,v in e.items() if k!="segments"} | dict(
            segment_count=len(segments),
            first_segment=segments[0]["segment"] if segments else None,
            last_segment=segments[-1]["segment"] if segments else None,
            max_segment_fence_seconds=max((s["submit_to_fence_seconds"] for s in segments), default=None))
    result=dict(schema="gfx803.lila.partial-run-audit.v1",plan_sha256=PLAN,log_sha256=sha(log),
        lease_sha256=hashlib.sha256(lease_raw).hexdigest(),source_head=HEAD,boot_id=BOOT,
        completed_updates=len(rows),tokens=sum(r["target_tokens"] for r in rows),
        prefix_charged_seconds=sum(r["seconds"] for r in rows),
        setup_seconds=sum(r.get("resident_setup_seconds",0) for r in rows),
        observed_native_evaluations=len(evals),incomplete_native_evaluation=evaluation is not None,
        max_logged_segment_fence_seconds=max((s["submit_to_fence_seconds"] for e in evals for s in e["segments"]),default=None),
        last_native_evaluations=[summary(e) for e in evals[-8:]],last_owner_stage_events=tail[-80:],
        last_completed_updates=rows[-4:],refusal_lines=failures[-12:],
        lease=dict(status=state["status"],exit_returncode=state["exit_returncode"],error_type=state["error_type"],
                   stage=state.get("stage"),kernel_observation_complete=ko.get("complete"),fault_lines=ko.get("fault_lines"),
                   process_group_observation=group),
        terminal_checkpoint_present=(root/"uninterrupted"/"step_000096.pt").exists(),
        scope="Logged evidence only; no route arrays or actual bank hashes in original generic baseline error; missing predicates remain unknown",
        gpu_executed=False,lease_modified=False,physical_retirement_certified=False)
    need(lease_path.read_bytes()==lease_raw, "lease changed during read-only audit")
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("run","log","lease"):p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(audit(a.run,a.log,a.lease),indent=2,allow_nan=False))


if __name__=="__main__":
    main()
