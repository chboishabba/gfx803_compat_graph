"""CPU-only checks for the narrow empirical experiment; no GPU or real lease."""
import sys
import tempfile
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import gfx803_topk_postfault_experiment as x

class PostFaultExperiment(unittest.TestCase):
    def fixture(self):
        return dict(status="blocked",boot_id=x.BOOT,device=x.DEVICE,pid=x.PID,
            case=5,plan_sha256=x.CONTROL_PLAN,exit_returncode=-6,exit_observed_ns=1,
            physical_retirement_certified=False,kernel_observation=dict(complete=True,
                observer_session_id="s",end_cursor="c",fault_lines=[
                    {"MESSAGE":x.DEVICE+" GPU fault detected: 146 0x0000480c"},
                    {"MESSAGE":x.DEVICE+" VM fault (0x0c, vmid 8, pasid 102) at page 0"}]))
    def test_exact_fault(self):
        x.prior_fault(self.fixture())
        for k,v in (("status","complete"),("boot_id","other"),("pid",0),("case",3),
                    ("exit_returncode",1),("plan_sha256","other")):
            with self.assertRaises(ValueError):x.prior_fault(dict(self.fixture(),**{k:v}))
    def test_other_fault(self):
        r=self.fixture()
        r["kernel_observation"]["fault_lines"].append({"MESSAGE":"GPU reset"})
        with self.assertRaises(ValueError):x.prior_fault(r)
    def test_incomplete(self):
        r=self.fixture();r["kernel_observation"]["complete"]=False
        with self.assertRaises(ValueError):x.prior_fault(r)
    def test_inventory(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"proc";k=Path(t)/"kfd";p.mkdir();k.mkdir()
            x.idle_process_inventory(p,k)
            (p/str(x.PID)).mkdir()
            with self.assertRaises(ValueError):x.idle_process_inventory(p,k)
            (p/str(x.PID)).rmdir()
            (k/"1").mkdir()
            with self.assertRaises(ValueError):x.idle_process_inventory(p,k)
            (k/"1").rmdir();k.rmdir()
            with self.assertRaises(ValueError):x.idle_process_inventory(p,k)
