import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_memory_progress import comparison_plan
from gfx803_memory_progress_gpu import validate

class MatchedPlan(unittest.TestCase):
    def test_every_arm_valid(self):
        p=comparison_plan()
        for arm in p["arms"].values():
            validate(**arm)
        self.assertFalse(p["auto_execute"])
    def test_single_factor(self):
        p=comparison_plan()
        for pair in p["pairs"]:
            a,b=(p["arms"][pair[k]] for k in ("reference","variant"))
            self.assertEqual([k for k in a if a[k]!=b[k]],[pair["factor"]])
    def test_tensor_bounds(self):
        validate("tensor_switch",4096,3,False,False)
        with self.assertRaises(ValueError):validate("tensor_switch",4096,4,False,False)
        with self.assertRaises(ValueError):validate("tensor_switch",4096,3,False,False,True)
