import sys
import unittest
from pathlib import Path
import tempfile
import json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_memory_progress import plan,run_cpu,analyse,STAGES

class MemoryProgress(unittest.TestCase):
    def test_gpu_inert(self):
        self.assertTrue(all(not x["executable"] for x in plan().values() if x["backend"]=="gpu"))
    def test_cpu_control(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"events"
            run_cpu(p,4096,3)
            x=analyse([json.loads(l) for l in p.read_text().splitlines()])
            self.assertEqual([r["status"] for r in x["operations"]],["verified"]*3)
    def events(self):
        return [dict(boot_id="b",run_id="r",backend="cpu",lane="host_copy",
                     operation=0,stage=s,monotonic_ns=i,ok=True) for i,s in enumerate(STAGES)]
    def test_missing_completion(self):
        self.assertEqual(analyse(self.events()[:2])["operations"][0]["status"],"incomplete_observation")
    def test_out_of_order(self):
        self.assertEqual(analyse(self.events()[::-1])["operations"][0]["status"],"invalid_sequence")
    def test_corruption(self):
        rows=self.events();rows[-1]["ok"]=False
        self.assertEqual(analyse(rows)["operations"][0]["status"],"verification_failed")
    def test_cross_boot(self):
        rows=self.events();rows[-1]["boot_id"]="other"
        self.assertNotIn("verified",[x["status"] for x in analyse(rows)["operations"]])
    def test_bounded(self):
        with self.assertRaises(ValueError):run_cpu(Path("unused"),1048577,1)
