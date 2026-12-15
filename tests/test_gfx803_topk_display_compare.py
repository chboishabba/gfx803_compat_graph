"""CPU-only paired timing disposition."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gfx803_topk_display_compare as c

class Compare(unittest.TestCase):
    def test_partial_and_threshold(self):
        a = dict(device="d", boot_id="b", warmup=10, iterations=50, timeout=90,
                 lila_head="l", observer_head="o", observer_sha256="s", sources={},
                 runtime=dict(hsa={"sha256":"h"}, kernel="k", torch_hip={"sha256":"a"},
                              environment={}))
        b = dict(a, runtime=dict(a["runtime"], torch_hip={"sha256":"b"}))
        row = dict(torch="t", hip="h", arch="gfx803", median_ms="1")
        q = c.compare((a,{3:row}), (b,{3:dict(row, median_ms="1.2")}))
        self.assertEqual(q["paired_count"], 1)
        self.assertEqual(q["exceeds_10_percent"], [3])
        self.assertFalse(q["complete_schaka_benchmark"])
        self.assertEqual(q["cases"][4]["status"], "known-fault-withheld")
        self.assertEqual(q["cases"][5]["status"], "known-fault-withheld")
        self.assertIn(5, c.HISTORICAL_DISPLAY_CASES)
        with self.assertRaises(ValueError):
            c.compare((a,{3:row}), (a,{3:row}))
        with self.assertRaises(ValueError):
            c.compare((a,{3:row}), (dict(b, boot_id="other"),{3:row}))

    def test_export_followup(self):
        import csv
        import tempfile
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "patched-followup.csv"
            rows = {i: dict(c.bench._base(i), status="ok", median_ms="1.0",
                            min_ms="0.9", values_ok="True", indices_ok="True",
                            torch="t", arch="gfx803", hip="h", error="")
                    for i in (0, 1, 5, 4)}
            with patch.object(c, "read_arm", return_value=({"reviewed_followup": True}, rows)):
                self.assertEqual(c.export_followup(d, path), 4)
                with path.open(newline="") as f:
                    got = list(csv.DictReader(f))
                self.assertEqual([x["shape"] for x in got],
                                 ["2x4", "2048x64", "32x151936", "32x151936"])
                self.assertEqual([x["dtype"] for x in got],
                                 ["float32", "float32", "float32", "float16"])
                self.assertNotIn("hip", got[0])
                with self.assertRaises(FileExistsError):
                    c.export_followup(d, path)
            for plan, bad_rows in (({"reviewed_followup": False}, rows),
                                    ({"reviewed_followup": True}, {0: rows[0]})):
                with patch.object(c, "read_arm", return_value=(plan, bad_rows)):
                    with self.assertRaises(ValueError):
                        c.export_followup(d, Path(d) / "bad.csv")
            self.assertFalse((Path(d) / "bad.csv").exists())

    def test_followup_scope(self):
        import gfx803_topk_display_qualification as q
        r = {"wheel": {"path": q.REVIEWED_WHEEL, "sha256": q.REVIEWED_WHEEL_SHA,
                        "hip_member_sha256": q.REVIEWED_HIP_SHA, "review_head": q.REVIEW_HEAD},
             "torch_hip": {"path": str(q.REVIEWED_OVERLAY / "torch-site/torch/lib/libtorch_hip.so"),
                           "sha256": q.REVIEWED_HIP_SHA}}
        p = dict(schema="gfx803.topk-display-plan.v1", cases=[0,1,5,4],
                 lila_head=q.FOLLOWUP_LILA_HEAD, observer_head=q.OBSERVER_HEAD,
                 reviewed_followup=True, warmup=5, iterations=50, timeout=90,
                 arm="candidate", runtime=r, gpu_executed=False,
                 physical_retirement_certified=False)
        a = {"reviewed_followup": True}
        self.assertEqual(c.arm_cases(p, a, "candidate"), {0, 1, 4, 5})
        for plan, receipt, arm in ((p, {}, "candidate"), (p, a, "control"),
                (dict(p, warmup=10), a, "candidate"),
                (dict(p, lila_head="unknown"), a, "candidate"),
                (dict(p, cases=[0,2]), a, "candidate"),
                (dict(p, runtime=dict(r, wheel=dict(r["wheel"], sha256="bad"))), a, "candidate")):
            with self.assertRaises(ValueError):
                c.arm_cases(plan, receipt, arm)
        self.assertEqual(c.arm_cases({}, {}, "control"), c.HISTORICAL_DISPLAY_CASES)


    def test_followup_artifact_bundle(self):
        """Exercise real read_arm/export against CPU-only synthetic files."""
        import csv
        import json
        import tempfile
        import gfx803_topk_display_qualification as q

        def fixture(root, mutate):
            p = dict(schema="gfx803.topk-display-plan.v1", arm="candidate",
                     cases=list(q.FOLLOWUP), reviewed_followup=True,
                     lila_head=q.FOLLOWUP_LILA_HEAD, observer_head=q.OBSERVER_HEAD,
                     warmup=5, iterations=50, timeout=90, gpu_executed=False,
                     physical_retirement_certified=False, boot_id="fixture",
                     runtime={"wheel": dict(path=q.REVIEWED_WHEEL,
                              sha256=q.REVIEWED_WHEEL_SHA,
                              hip_member_sha256=q.REVIEWED_HIP_SHA,
                              review_head=q.REVIEW_HEAD),
                              "torch_hip": dict(path=str(q.REVIEWED_OVERLAY /
                                  "torch-site/torch/lib/libtorch_hip.so"),
                                  sha256=q.REVIEWED_HIP_SHA)})
            rows = [dict(c.bench._base(i), status="ok", median_ms=1.0, min_ms=0.9,
                         values_ok=True, indices_ok=True, torch="t", hip="h",
                         arch="gfx803") for i in p["cases"]]
            if mutate == "missing":
                p["cases"].pop()
                rows.pop()
            if mutate == "wrong":
                rows[1]["values_ok"] = False
            if mutate == "nan":
                rows[0]["median_ms"] = float("nan")
            if mutate == "wheel":
                p["runtime"]["wheel"]["sha256"] = "bad"
            if mutate == "owner":
                p["lila_head"] = "bad"
            if mutate == "warmup":
                p["warmup"] = 10
            if mutate == "duplicate":
                p["cases"].append(0)
                rows.append(rows[0])

            def write(path, data):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(data))
                return c.sha(path)

            ph = write(root / "plan.json", p)
            with (root / "observed.csv").open("w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=c.bench.FIELDS)
                w.writeheader()
                w.writerows(rows)
            ev = []
            for row in rows:
                i = row["case"]
                folder = root / f"case-{i}"
                dh = write(folder / "diagnostic.json", dict(row=row, plan_sha256=ph,
                           runtime=p["runtime"], gpu_executed=True,
                           physical_retirement_certified=False))
                gh = write(folder / "display-progress.json",
                           dict(positive_during=mutate != "display", positive_after=True))
                ev.append(dict(case=i, diagnostic_sha256=dh, display_sha256=gh))
            oh = write(root / "runtime/observer_test/finish.json",
                       dict(host_observation_complete=mutate != "observer",
                            errors=[], boot_id="fixture"))
            r = dict(schema="gfx803.topk-display-accepted.v1", plan_sha256=ph,
                     plan=p, csv_sha256=c.sha(root / "observed.csv"),
                     observer_id="test", observer_finish_sha256=oh, cases=p["cases"],
                     case_evidence=ev, physical_retirement_certified=False,
                     complete_schaka_benchmark=False, reviewed_followup=mutate != "scope")
            write(root / "accepted.json", r)
            if mutate == "tamper":
                (root / "case-0/diagnostic.json").write_text("{}")
            if mutate == "csv":
                (root / "observed.csv").write_text("tampered")
            if mutate == "no_accept":
                (root / "accepted.json").unlink()

        for mutate in (None, "missing", "wrong", "nan", "wheel", "owner", "warmup",
                       "duplicate", "display", "observer", "scope", "tamper", "csv",
                       "no_accept"):
            with self.subTest(mutate=mutate), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                fixture(root, mutate)
                out = root / "export.csv"
                if mutate is None:
                    self.assertEqual(c.export_followup(root, out), 4)
                    with out.open(newline="") as f:
                        rows = list(csv.DictReader(f))
                    self.assertEqual([r["dtype"] for r in rows],
                                     ["float32", "float32", "float32", "float16"])
                    with self.assertRaises(FileExistsError):
                        c.export_followup(root, out)
                else:
                    with self.assertRaises((ValueError, FileNotFoundError)):
                        c.export_followup(root, out)
                    self.assertFalse(out.exists())

if __name__ == "__main__":
    unittest.main()
