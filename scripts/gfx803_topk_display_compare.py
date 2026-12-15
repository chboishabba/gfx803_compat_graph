#!/usr/bin/env python3
"""Offline Schaka TopK comparison; partial comparisons never claim full pass."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import sys

import gfx803_topk_pr8_benchmark as bench

# Historical accepted v1 receipts predate the new case-5 exclusion.
# Offline reading is not new GPU admission; preserve original evidence.
HISTORICAL_DISPLAY_CASES = frozenset((2, 3, 5, 6, 7, 8))

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def arm_cases(p, r, arm):
    """Historical evidence and exact reviewed follow-up have disjoint policies."""
    followup = p.get("reviewed_followup", False)
    require(type(followup) is bool and r.get("reviewed_followup", False) is followup,
            "follow-up receipt/plan mismatch")
    if not followup:
        return HISTORICAL_DISPLAY_CASES
    import gfx803_topk_display_qualification as qualification
    require(arm == "candidate", "reviewed follow-up is candidate only")
    qualification.validate_plan(p)
    return frozenset(qualification.FOLLOWUP)


def export_followup(root, output):
    """Emit only observed, independently accepted rows in Schaka's CSV format."""
    p, rows = read_arm(root, "candidate")
    require(p.get("reviewed_followup") is True and set(rows) == {0, 1, 4, 5},
            "all four requested reviewed follow-up cases required")
    fields = ("shape", "k", "dtype", "status", "median_ms", "min_ms",
              "values_ok", "indices_ok", "torch", "arch", "error")
    with Path(output).open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows[i] for i in sorted(rows))
    return len(rows)


def read_arm(root, arm):
    root = Path(root)
    r = json.loads((root / "accepted.json").read_bytes())
    plan = root / "plan.json"
    require(sha(plan) == r["plan_sha256"], "plan digest mismatch")
    p = json.loads(plan.read_bytes())
    require(p == r["plan"], "plan content mismatch")
    require(r["schema"] == "gfx803.topk-display-accepted.v1" and p["arm"] == arm
            and r["physical_retirement_certified"] is False
            and r["complete_schaka_benchmark"] is False, "accepted scoped arm required")
    allowed = arm_cases(p, r, arm)
    path = root / "observed.csv"
    require(sha(path) == r["csv_sha256"], "CSV digest mismatch")
    observer = root / "runtime" / ("observer_" + r["observer_id"]) / "finish.json"
    require(sha(observer) == r["observer_finish_sha256"], "observer digest mismatch")
    q = json.loads(observer.read_bytes())
    require(q["host_observation_complete"] is True and not q["errors"]
            and q["boot_id"] == p["boot_id"], "observer completion required")
    rows = {}
    with path.open(newline="") as f:
        for row in csv.DictReader(f):
            i = int(row["case"])
            require(i not in rows and i in allowed, "unexpected case")
            b = bench._base(i)
            require(all(row[k] == str(b[k]) for k in ("shape", "k", "dtype"))
                    and row["status"] == "ok" and row["values_ok"] == row["indices_ok"] == "True"
                    and row["arch"].startswith("gfx803"), "case identity/correctness")
            for k in ("median_ms", "min_ms"):
                x = float(row[k])
                require(math.isfinite(x) and x > 0, "invalid timing")
            require(float(row["min_ms"]) <= float(row["median_ms"]), "invalid minimum")
            rows[i] = row
    require(list(rows) == r["cases"] == p["cases"], "CSV scope mismatch")
    evidence = r["case_evidence"]
    require([e["case"] for e in evidence] == p["cases"], "case evidence scope")
    for e in evidence:
        i = e["case"]
        out = root / ("case-%d" % i)
        diagnostic = out / "diagnostic.json"
        display = out / "display-progress.json"
        require(sha(diagnostic) == e["diagnostic_sha256"] and
                sha(display) == e["display_sha256"], "case evidence digest mismatch")
        d, g = json.loads(diagnostic.read_bytes()), json.loads(display.read_bytes())
        require(d["plan_sha256"] == r["plan_sha256"] and d["runtime"] == p["runtime"]
                and d["gpu_executed"] is True and d["physical_retirement_certified"] is False
                and all(str(v) == rows[i][k] for k, v in d["row"].items())
                and g["positive_during"] is True and g["positive_after"] is True,
                "case evidence disagrees with observed CSV")
    return p, rows

def compare(control, candidate):
    a, ar = control
    b, br = candidate
    require(not a.get("reviewed_followup", False) and not b.get("reviewed_followup", False),
            "follow-up is not a matched unpatched/patched campaign")
    require(all(a[k] == b[k] for k in ("device", "boot_id", "warmup", "iterations", "timeout",
            "lila_head", "observer_head", "observer_sha256", "sources")), "unmatched campaign")
    require(all(a["runtime"][k] == b["runtime"][k] for k in ("hsa", "kernel")),
            "unmatched kernel/HSA runtime")
    require(a["runtime"]["torch_hip"]["sha256"] != b["runtime"]["torch_hip"]["sha256"],
            "identical torch binaries are not a patch comparison")
    # Loader paths are expected to differ between Torch overlays. Their
    # equality is not assumed: retain both complete runtime registrations.
    for k in a["runtime"]["environment"]:
        if k not in ("LD_LIBRARY_PATH", "PYTHONPATH"):
            require(a["runtime"]["environment"][k] == b["runtime"]["environment"][k],
                    "unmatched runtime environment: " + k)
    results = []
    for i in range(len(bench.CASES)):
        row = bench._base(i)
        if i not in ar or i not in br:
            row.update(status="known-fault-withheld" if i in bench.HAZARDOUS_CASES
                       else "unmeasured")
        else:
            x, y = ar[i], br[i]
            require(x["torch"] == y["torch"] and x["hip"] == y["hip"]
                    and x["arch"] == y["arch"], "unmatched reported runtime")
            t0, t1 = float(x["median_ms"]), float(y["median_ms"])
            pct = 100 * (t1 / t0 - 1)
            row.update(status="paired", control_ms=t0, candidate_ms=t1, change_percent=pct,
                       exceeds_10_percent=pct > 10)
        results.append(row)
    paired = [r for r in results if r["status"] == "paired"]
    return dict(schema="gfx803.topk-scoped-comparison.v1", control=a, candidate=b,
                cases=results, paired_count=len(paired),
                exceeds_10_percent=[r["case"] for r in paired if r["exceeds_10_percent"]],
                reviewed_source_proven=False, control_source_proven=False,
                complete_schaka_benchmark=False, performance_acceptance="incomplete",
                physical_retirement_certified=False)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--control", type=Path)
    p.add_argument("--candidate", type=Path)
    p.add_argument("--reviewed-followup", type=Path, help="export four accepted reviewed cases only")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    if a.reviewed_followup is not None:
        require(a.control is None and a.candidate is None, "choose export or comparison")
        print("exported %d/4 reviewed follow-up cases; not a matched A/B" %
              export_followup(a.reviewed_followup, a.out))
        return 0
    require(a.control is not None and a.candidate is not None, "both comparison arms required")
    q = compare(read_arm(a.control, "control"), read_arm(a.candidate, "candidate"))
    with a.out.open("x") as f:
        json.dump(q, f, indent=2, allow_nan=False)
        f.write("\n")
    print("paired=%d/9; >10%% regression cases=%s; full acceptance incomplete" %
          (q["paired_count"], q["exceeds_10_percent"]))
    return 0

if __name__ == "__main__":
    sys.exit(main())
