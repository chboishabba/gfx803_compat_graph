"""CPU-only tests; no torch import, device access or lease mutation."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gfx803_topk_display_qualification as q

class TopKDisplay(unittest.TestCase):
    def test_cases(self):
        self.assertEqual(q.cases(q.SAFE), (3, 5, 6, 7, 8, 2))
        for bad in ([], [0], [1], [4], [3, 4], [3, 3], [True], [9]):
            with self.assertRaises(ValueError):
                q.cases(bad)

    def test_wheel_provenance(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            lib = p / "libtorch_hip.so"
            lib.write_bytes(b"fixture")
            wheel = p / "torch.whl"
            with zipfile.ZipFile(wheel, "w") as z:
                z.writestr("torch/lib/libtorch_hip.so", b"fixture")
            r = q.wheel_identity(wheel, q.file_id(lib))
            self.assertFalse(r["reviewed_source_proven"])
            self.assertEqual(r["scope"], "other-wheel-source-unverified")
            lib.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                q.wheel_identity(wheel, q.file_id(lib))

    def test_plan_scope(self):
        p = dict(schema="gfx803.topk-display-plan.v1", cases=[3],
                 lila_head=q.LILA_HEAD, observer_head=q.OBSERVER_HEAD,
                 warmup=10, iterations=50, timeout=90, arm="control",
                 runtime={"wheel": None}, gpu_executed=False,
                 physical_retirement_certified=False)
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "plan.json"
            q.write_new(path, p)
            self.assertEqual(q.load_plan(path, q.sha(path)), p)
            with self.assertRaises(ValueError):
                q.load_plan(path, "0" * 64)
            with self.assertRaises(FileExistsError):
                q.write_new(path, p)
        for change in ({"cases":[4]}, {"warmup":0}, {"iterations":51},
                       {"timeout":300}, {"arm":"candidate"}, {"gpu_executed":True},
                       {"physical_retirement_certified":True}):
            with self.assertRaises(ValueError):
                q.validate_plan(dict(p, **change))

if __name__ == "__main__":
    unittest.main()
