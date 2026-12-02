import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_memory_progress_gpu import validate,LANES
from gfx803_memory_progress import analyse

class GPUPlan(unittest.TestCase):
    def test_single_lane(self):
        for lane in LANES:validate(lane,4096,6 if lane=="gemm_copy_chain" else 5 if lane=="historical_switch" else 3 if lane=="tensor_switch" else 2,False,False)
    def test_pressure_cap(self):
        with self.assertRaises(ValueError):validate("h2d",65537,2,False,False)
    def test_iteration_cap(self):
        with self.assertRaises(ValueError):validate("h2d",4096,9,False,False)
    def test_pinning_scope(self):
        with self.assertRaises(ValueError):validate("d2d",4096,2,True,False)
    def test_resident_stable(self):
        with self.assertRaises(ValueError):validate("resident_compute",4096,2,False,True)
    def test_auxiliary_stage_join(self):
        rows=[dict(boot_id="b",run_id="r",backend="hip",lane="h2d",operation=0,
             stage=s,monotonic_ns=i,ok=True) for i,s in enumerate(
             ("setup_begin","allocated","submitted","api_return","completed","verify_begin","verified"))]
        self.assertEqual(analyse(rows)["operations"][0]["status"],"verified")
    def test_api_return_not_completion(self):
        rows=[dict(boot_id="b",run_id="r",backend="hip",lane="h2d",operation=0,
             stage=s,monotonic_ns=i) for i,s in enumerate(("allocated","submitted","api_return"))]
        self.assertEqual(analyse(rows)["operations"][0]["status"],"incomplete_observation")
