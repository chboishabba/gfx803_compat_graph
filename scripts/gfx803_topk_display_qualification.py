#!/usr/bin/env python3
"""Bounded display-active TopK qualification using the existing LILA owners.

Unpatched display-active controls remain suspended after the December fault.
The exact published reviewed wheel has a separate explicitly selected
follow-up scope for the four maintainer-requested cases. An eligible lease
and observation remain required; no claim of physical fault recovery.
"""
import argparse
import csv
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import zipfile

import gfx803_topk_pr8_benchmark as bench

ROOT = Path(__file__).resolve().parents[1]
LILA_HEAD = "fcaea1964e67754b61b6cc3953021cac4db744f8"
# The exact owner used for the successful same-boot discovery. Normal
# lease APIs and passive observer remain compatible; no recovery override.
FOLLOWUP_LILA_HEAD = "ff2974de22f528de93c50f065c40cdebfb276da9"
OBSERVER_HEAD = "0d320de39ff19073bfd14c0de2fe3bf878b74c3d"
REVIEW_HEAD = "31606972555846a3d5ba15fc4abcc1d01cb09ef7"
ORIGINAL_WHEEL = "0968548982ba69858d2dfe4ec0090ef1ce41ed610f0f9b3b9f38aebe0f0319eb"
SAFE = bench.planned_cases(set())
FOLLOWUP = (0, 1, 5, 4)
REVIEWED_OVERLAY = Path("/nix/store/prj453g5jjbhwy2lhs082llf83y82i6p-gfx803-schaka101-torch-candidate-overlay")
REVIEWED_WHEEL = "/nix/store/7grg5pwifpm8a9vh3ssr61r4z8pcn0i3-torch-2.14.0+gitd70fd61-cp312-cp312-linux_x86_64.whl"
REVIEWED_WHEEL_SHA = "d48d38fd700f813b2f3ec74a4ad31b8b985f4fb43f1760dfe7d664ede2560a41"
REVIEWED_HIP_SHA = "f91ca4e1687c39e410ba9f61dd19d90e48493d84387fc6471c48ad5b200330c0"
REVIEWED_BUILD_SHA = "43195a29daa274a0fb8b4f932790101c27c9c0c84cba380e8a915b3f19ecd2eb"
TIMEOUT = 90
ENV = ("LD_LIBRARY_PATH", "LD_PRELOAD", "HIP_VISIBLE_DEVICES", "ROCR_VISIBLE_DEVICES",
       "CUDA_VISIBLE_DEVICES", "HSA_OVERRIDE_GFX_VERSION", "ROC_ENABLE_PRE_VEGA",
       "PYTHONPATH", "HSA_ENABLE_SDMA", "HSA_ENABLE_INTERRUPT")

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
                                   text=True, timeout=10).strip()

def owners(root, head=LILA_HEAD):
    root = Path(root).resolve(strict=True)
    require(head in (LILA_HEAD, FOLLOWUP_LILA_HEAD) and
            git(root, "rev-parse", "HEAD") == head, "exact LILA owner checkout required")
    require(not git(root, "status", "--porcelain", "--untracked-files=all"),
            "LILA owner checkout must be clean")
    sys.path.insert(0, str(root))
    from scripts import x369_device_lease as lease
    from scripts import x369_gfx803_observer as observer
    from scripts import x369_packed_display_execution as display
    for module in (lease, observer, display):
        require(Path(module.__file__).resolve().is_relative_to(root / "scripts"),
                "wrong imported owner")
    return lease, observer, display

def require_arm(arm):
    require(arm == "candidate", "display-active control suspended after case 5 GPU VM fault; independently recoverable hardware required")

def cases(values, reviewed_followup=False):
    require(type(reviewed_followup) is bool, "invalid follow-up selector")
    values = tuple(values)
    allowed = FOLLOWUP if reviewed_followup else SAFE
    require(bool(values) and len(set(values)) == len(values)
            and all(type(i) is int and i in allowed for i in values),
            "only the selected candidate scope; no duplicates")
    return values

def validate_reviewed_runtime(r):
    # Pure plan checks. The original complete build receipt and immutable
    # overlay are reopened by verify_reviewed_closure before GPU work.
    w = r["wheel"]
    lib = r["torch_hip"]
    require(isinstance(w, dict) and w.get("path") == REVIEWED_WHEEL
            and w.get("sha256") == REVIEWED_WHEEL_SHA
            and w.get("hip_member_sha256") == REVIEWED_HIP_SHA
            and w.get("review_head") == REVIEW_HEAD
            and lib.get("path") == str(REVIEWED_OVERLAY / "torch-site/torch/lib/libtorch_hip.so")
            and lib.get("sha256") == REVIEWED_HIP_SHA,
            "follow-up requires exact published reviewed wheel and installed HIP member")

def verify_reviewed_closure(r):
    validate_reviewed_runtime(r)
    receipt = REVIEWED_OVERLAY / "share/gfx803/reviewed-build-receipt.json"
    require(sha(receipt) == REVIEWED_BUILD_SHA, "exact published build receipt required")
    b = json.loads(receipt.read_bytes())
    root = (REVIEWED_OVERLAY / "rocm").resolve(strict=True)
    require(b["review_head"] == REVIEW_HEAD and b["wheel_store"] == REVIEWED_WHEEL
            and b["wheel_sha256"] == REVIEWED_WHEEL_SHA
            and b["hip_member_sha256"] == REVIEWED_HIP_SHA
            and Path(b["rocm_store"]).resolve(strict=True) == root
            and (REVIEWED_OVERLAY / "pinned-wheel").resolve(strict=True) == Path(REVIEWED_WHEEL)
            and (REVIEWED_OVERLAY / "original-venv").resolve(strict=True)
                == Path(b["venv_store"]).resolve(strict=True),
            "reviewed closure identity changed")
    require(r["python"] == file_id(REVIEWED_OVERLAY / "original-venv/bin/python")
            and r["hsa"] == file_id(root / "lib/libhsa-runtime64.so.1"),
            "expected reviewed interpreter and HSA library")
    env = r["environment"]
    require(env["PYTHONPATH"] == str(REVIEWED_OVERLAY / "torch-site")
            and env["LD_LIBRARY_PATH"] == str(root / "lib") + ":" + str(root / "core-10.1/lib")
            and env["LD_PRELOAD"] == str(root / "lib/libgfx803_sgemm_shim.so"),
            "expected published wrapper environment; no host runtime fallback")

def file_id(path):
    p = Path(path).resolve(strict=True)
    require(p.is_file(), "runtime file required")
    return dict(path=str(p), sha256=sha(p))

def torch_lib():
    spec = importlib.util.find_spec("torch")
    require(spec is not None and spec.origin, "torch module not found")
    return Path(spec.origin).resolve().parent / "lib/libtorch_hip.so"

def wheel_identity(path, lib):
    if path is None:
        return None
    w = file_id(path)
    with zipfile.ZipFile(w["path"]) as z:
        names = [n for n in z.namelist() if n == "torch/lib/libtorch_hip.so"]
        require(len(names) == 1, "one exact torch HIP member required")
        with z.open(names[0]) as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
    require(digest == lib["sha256"], "wheel HIP bytes differ from selected installation")
    w.update(hip_member_sha256=digest, scope=("original-20261110" if
             w["sha256"] == ORIGINAL_WHEEL else "other-wheel-source-unverified"),
             reviewed_source_proven=False, review_head=REVIEW_HEAD)
    return w

def runtime(hsa, wheel=None):
    require(os.environ.get("X369_REQUIRE_HEADLESS") != "1",
            "explicit headless policy cannot be overridden")
    for name in ("HIP_VISIBLE_DEVICES", "ROCR_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES"):
        require(os.environ.get(name) in (None, "0"), "unexpected GPU visibility: " + name)
    lib = file_id(torch_lib())
    return dict(python=file_id(sys.executable), torch_hip=lib, hsa=file_id(hsa),
                environment={k: os.environ.get(k) for k in ENV},
                wheel=wheel_identity(wheel, lib), kernel=os.uname().release)

def mapped(name):
    found = set()
    for line in Path("/proc/self/maps").read_text().splitlines():
        fields = line.split(None, 5)
        if len(fields) == 6 and fields[5].startswith("/") and name in Path(fields[5]).name:
            require(not fields[5].endswith(" (deleted)"), "deleted mapped runtime")
            found.add(str(Path(fields[5]).resolve(strict=True)))
    return found

def check_mapped(r):
    for key, name in (("torch_hip", "libtorch_hip.so"), ("hsa", "libhsa-runtime64.so")):
        expected = r[key]
        require(mapped(name) == {expected["path"]}, "unexpected mapped " + key)
        require(file_id(expected["path"]) == expected, "mapped runtime bytes changed")

def validate_plan(p):
    require(p.get("schema") == "gfx803.topk-display-plan.v1", "plan schema")
    require_arm(p["arm"])
    followup = p.get("reviewed_followup", False)
    cases(p["cases"], followup)
    if followup:
        validate_reviewed_runtime(p["runtime"])
    allowed_heads = (LILA_HEAD, FOLLOWUP_LILA_HEAD) if followup else (LILA_HEAD,)
    require(p["lila_head"] in allowed_heads and p["observer_head"] == OBSERVER_HEAD,
            "owner identity")
    require(p["warmup"] == (5 if followup else 10)
            and p["iterations"] == 50 and p["timeout"] == TIMEOUT,
            "fixed benchmark scope")
    require(p["arm"] in ("control", "candidate") and
            (p["runtime"]["wheel"] is not None) == (p["arm"] == "candidate"),
            "candidate must bind actual wheel bytes; control is operator-labelled")
    require(p["gpu_executed"] is False and p["physical_retirement_certified"] is False,
            "CPU-only plan cannot assert physical admission")
    return p

def write_new(path, row):
    with Path(path).open("x") as f:
        json.dump(row, f, allow_nan=False, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())

def load_plan(path, digest):
    raw = Path(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest, "plan digest mismatch")
    return validate_plan(json.loads(raw))

def source_identity():
    return dict(adapter=sha(__file__), benchmark=sha(bench.__file__))

def prepare(a):
    require_arm(a.arm)
    selected = cases(a.cases, a.reviewed_followup)
    head = git(a.lila_root, "rev-parse", "HEAD") if a.reviewed_followup else LILA_HEAD
    lease, observer, display = owners(a.lila_root, head)
    local = lease.local_lease()
    local.check_current_cold_boot()
    r = runtime(a.hsa_lib, a.wheel)
    require((a.wheel is not None) == (a.arm == "candidate"), "candidate requires wheel")
    if a.reviewed_followup:
        verify_reviewed_closure(r)
    desktop = display.snapshot(local.device)
    p = dict(schema="gfx803.topk-display-plan.v1", lila_root=str(a.lila_root.resolve()),
             lila_head=head, observer_head=OBSERVER_HEAD,
             observer_sha256=hashlib.sha256(observer.pinned_source(ROOT, OBSERVER_HEAD)).hexdigest(),
             sources=source_identity(), arm=a.arm, cases=list(selected),
             reviewed_followup=a.reviewed_followup, warmup=5 if a.reviewed_followup else 10,
             iterations=50, timeout=TIMEOUT, runtime=r, device=local.device, boot_id=local.boot_id,
             lease_sha256=sha(local.state), display=desktop, gpu_executed=False,
             physical_retirement_certified=False)
    write_new(a.plan, validate_plan(p))
    print("plan_sha256=" + sha(a.plan))

def verify_live(p, local, display, expected_lease, *, verify_wheel=False):
    local.check_current_cold_boot()
    require(local.device == p["device"] and local.boot_id == p["boot_id"]
            and sha(local.state) == expected_lease, "current lease/boot differs from plan")
    w = p["runtime"]["wheel"]
    # The wheel is a provenance input, not a loaded executable. Reopen it
    # once at session start; subsequent cases rehash the installed runtime.
    expected = p["runtime"] if verify_wheel else dict(p["runtime"], wheel=None)
    require(runtime(p["runtime"]["hsa"]["path"],
                    w["path"] if verify_wheel and w is not None else None)
            == expected and source_identity() == p["sources"], "runtime/source changed")
    if p.get("reviewed_followup", False):
        verify_reviewed_closure(p["runtime"])
    display.delta(p["display"], display.snapshot(local.device))

def child(a, p, lease, display):
    followup = p.get("reviewed_followup", False)
    require(a.case in cases(p["cases"], followup) and a.expected_lease, "registered child case required")
    local = lease.local_lease()
    guard = local.root / "supervisor.lock"
    require(a.guard_fd is not None and os.path.samestat(os.fstat(a.guard_fd), guard.stat()),
            "inherited supervisor guard required")
    fcntl.flock(a.guard_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    verify_live(p, local, display, a.expected_lease)
    with lease.device_session() as owner:
        require(sha(owner.state) == a.expected_lease, "lease changed before arm")
        owner.arm(stage="topk_import", workload="schaka-topk-control",
                  plan_sha256=a.plan_sha256, case=a.case, physical_retirement_certified=False)
        import torch
        check_mapped(p["runtime"])
        owner.stage("topk_benchmark")
        row = bench._base(a.case)
        row.update(bench._one(a.case, p["warmup"], p["iterations"], ordered_fp32=followup))
        torch.cuda.synchronize()
        check_mapped(p["runtime"])
        row["status"] = "ok" if row["values_ok"] and row["indices_ok"] else "wrong-result"
        lease.write_atomic(a.output / "diagnostic.json", dict(row=row,
            plan_sha256=a.plan_sha256, runtime=p["runtime"], gpu_executed=True,
            physical_retirement_certified=False))
        require(row["status"] == "ok", "TopK correctness refusal")

def execute(a, p, lease, observer, display):
    require(a.guard_fd is None and a.case is None and a.expected_lease is None,
            "child fields are supervisor-owned")
    local = lease.local_lease()
    verify_live(p, local, display, p["lease_sha256"], verify_wheel=True)
    require(hashlib.sha256(observer.pinned_source(ROOT, OBSERVER_HEAD)).hexdigest()
            == p["observer_sha256"], "observer source changed")
    a.output.mkdir(parents=True, exist_ok=False)
    with (a.output / "plan.json").open("xb") as f:
        raw = a.plan.read_bytes()
        require(hashlib.sha256(raw).hexdigest() == a.plan_sha256, "plan changed")
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    obs = SimpleNamespace(output=a.output, gfx803_observer_root=ROOT,
                          gfx803_observer_head=OBSERVER_HEAD,
                          gfx803_observer_seconds=180 + len(p["cases"]) * 150)
    expected = p["lease_sha256"]
    rows = []
    evidence = []
    with observer.passive_observation(obs, a.plan_sha256):
        lease.GATE_OBSERVER = obs._gfx803_observer
        observer_id = obs._gfx803_observer.id
        try:
            for i in p["cases"]:
                out = a.output / ("case-%d" % i)
                out.mkdir()
                monitor = display.DisplayProgress(local.device, out)
                with lease.begin_supervision() as token:
                    verify_live(p, local, display, expected)
                    # Hashing large libraries and reopening the journal must
                    # precede the first timed display sample.
                    obs._gfx803_observer.admit(TIMEOUT)
                    monitor.before()
                    cmd = [sys.executable, str(Path(__file__).resolve()), "child",
                           "--plan", str(a.plan.resolve()), "--plan-sha256", a.plan_sha256,
                           "--output", str(out.resolve()), "--case", str(i),
                           "--expected-lease", expected, "--guard-fd", str(token.guard.fileno())]
                    proc = token.spawn(cmd, cwd=ROOT)
                    try:
                        rc = display.wait_observed(proc, monitor, obs._gfx803_observer, TIMEOUT)
                        if rc:
                            raise subprocess.CalledProcessError(rc, cmd)
                    finally:
                        primary = sys.exc_info()[1]
                        _, errors = lease.cleanup_supervised(proc, token, monitor=monitor, primary=primary)
                        lease.require_cleanup(errors, primary)
                    with local.lock():
                        state = local.read()
                        j = state["kernel_observation"]
                        require(state["status"] == "complete" and state["pid"] == proc.pid
                                and state["exit_returncode"] == 0 and j["complete"] is True
                                and not j["fault_lines"] and j["observer_session_id"] == observer_id,
                                "independent observed child exit required")
                        expected = sha(local.state)
                    d = json.loads((out / "diagnostic.json").read_bytes())
                    q = json.loads((out / "display-progress.json").read_bytes())
                    require(d["plan_sha256"] == a.plan_sha256 and d["row"]["case"] == i
                            and d["row"]["status"] == "ok" and q["positive_during"] is True
                            and q["positive_after"] is True, "missing case/display evidence")
                    rows.append(d["row"])
                    evidence.append(dict(case=i, diagnostic_sha256=sha(out / "diagnostic.json"),
                                         display_sha256=sha(out / "display-progress.json")))
                    bench._write(a.output / "observed.csv", rows)
        finally:
            lease.GATE_OBSERVER = None
    finish = a.output / "runtime" / ("observer_" + observer_id) / "finish.json"
    q = json.loads(finish.read_bytes())
    require(q["host_observation_complete"] is True and not q["errors"]
            and q["boot_id"] == p["boot_id"], "observer completion required")
    with local.lock():
        require(sha(local.state) == expected, "lease changed before publication")
        write_new(a.output / "accepted.json", dict(schema="gfx803.topk-display-accepted.v1",
                  plan_sha256=a.plan_sha256, plan=p, csv_sha256=sha(a.output / "observed.csv"),
                  cases=p["cases"], case_evidence=evidence, observer_id=observer_id,
                  observer_finish_sha256=sha(finish),
                  lease_sha256=expected, physical_retirement_certified=False,
                  reviewed_followup=p.get("reviewed_followup", False),
                  complete_schaka_benchmark=False))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "execute", "child"))
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--plan-sha256")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--lila-root", type=Path)
    parser.add_argument("--hsa-lib", type=Path)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--arm", choices=("control", "candidate"))
    parser.add_argument("--cases", type=int, nargs="+")
    parser.add_argument("--reviewed-followup", action="store_true",
                        help="prepare only: exact published wheel, cases 0/1/5/4; residual display hang risk")
    parser.add_argument("--case", type=int)
    parser.add_argument("--guard-fd", type=int)
    parser.add_argument("--expected-lease")
    a = parser.parse_args()
    if a.action == "prepare":
        require(a.lila_root and a.hsa_lib and a.arm, "prepare requires owner, HSA and arm")
        if a.cases is None:
            a.cases = list(FOLLOWUP if a.reviewed_followup else SAFE)
        prepare(a)
        return
    require(not a.reviewed_followup and a.cases is None, "execution scope is sealed in plan")
    require(a.plan_sha256 and a.output, "sealed plan and fresh output required")
    p = load_plan(a.plan, a.plan_sha256)
    lease, observer, display = owners(p["lila_root"], p["lila_head"])
    if a.action == "child":
        child(a, p, lease, display)
    else:
        execute(a, p, lease, observer, display)

if __name__ == "__main__":
    main()
