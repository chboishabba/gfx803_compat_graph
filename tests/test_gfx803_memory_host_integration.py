import sys
import unittest
import tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_memory_progress_join import join
from gfx803_memory_runtime import file_identity,verify_expected,FAMILIES
from gfx803_host_progress_supervisor import supervise

class Integration(unittest.TestCase):
    def events(self):
        return [dict(boot_id="b",run_id="r",backend="hip",lane="h2d",operation=0,
            stage=s,monotonic_ns=t,ok=True) for s,t in
            zip(("allocated","submitted","completed","verified"),(1,2,10,11))]
    def test_latency_not_causal(self):
        x=join(self.events(),[],4)
        self.assertEqual(x["root_cause"],"unresolved")
        self.assertIn("observed_wall_latency_above_declared_threshold",x["memory"]["operations"][0]["flags"])
    def test_threshold(self):
        with self.assertRaises(ValueError):join([],[],0)
    def test_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"file";p.write_bytes(b"abc")
            self.assertEqual(file_identity(p)["sha256"],"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
    def test_runtime_missing(self):
        with self.assertRaises(ValueError):verify_expected({}, {})
    def test_runtime_mismatch(self):
        with self.assertRaises(ValueError):verify_expected({k:{"sha256":"a"} for k in FAMILIES},{k:"b" for k in FAMILIES})
    def test_supervisor_cpu(self):
        self.assertEqual(supervise([sys.executable,"-c","pass"],2)["returncode"],0)
