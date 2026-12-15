import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import gfx803_repro_observe as obs

class Observe(unittest.TestCase):
    def test_cpu_child(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"capture"
            r=obs.observe([sys.executable,"-c","print('CPU-only child')"],out,3)
            self.assertEqual(r["status"],"worker_returned")
            self.assertEqual(r["worker_rc"],0)
            self.assertTrue(r["observer_coverage"])
            self.assertEqual(json.loads((out/"supervisor.json").read_text()),r)
    def test_timeout(self):
        with tempfile.TemporaryDirectory() as d:
            r=obs.observe([sys.executable,"-c","import time;time.sleep(20)"],Path(d)/"capture",1)
            self.assertEqual(r["status"],"worker_timeout")
            self.assertNotEqual(r["worker_rc"],0)
    def test_cap(self):
        with self.assertRaises(ValueError):obs.observe([],Path("unused"),76)
