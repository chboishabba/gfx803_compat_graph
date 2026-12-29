import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_recovery_generation import *

def healthy():
    s=State()
    for g in ("hardware","queues","backing","invalidation","mappings","fences","kfd_resume","fresh_graphics","fresh_compute"):
        s=certify(s,g,s.generation)
    return s

class GenerationTests(unittest.TestCase):
    def test_fresh_success(self):
        self.assertTrue(admit(healthy()).admitted)
    def test_report_not_recovery(self):
        s=replace(State(),reported_reset_success=True)
        self.assertTrue(admit(s,True).admitted)
        self.assertFalse(admit(s).admitted)
    def test_reset_revokes_all(self):
        s=reset(admit(healthy()))
        self.assertFalse(s.admitted)
        self.assertFalse(any(valid(s,g) for g in GATES))
    def test_stale_event(self):
        s=reset(healthy())
        self.assertEqual(certify(s,"hardware",0),s)
    def test_dependency(self):
        self.assertEqual(certify(State(),"mappings",0),State())
    def test_failed_quiesce_blocks(self):
        s=fail(healthy())
        self.assertFalse(admit(s).admitted)
        self.assertEqual(certify(s,"invalidation",0),s)
    def test_invalidation_revokes(self):
        s=invalidate(admit(healthy()))
        self.assertFalse(s.admitted)
        self.assertFalse(valid(s,"mappings"))
        self.assertFalse(valid(s,"fences"))
    def test_exhaustive(self):
        self.assertIsNotNone(explore(True,1)["unsafe_trace"])
        result=explore(False,1)
        self.assertIsNone(result["unsafe_trace"])
        self.assertGreater(result["valid_admitted_states"],0)
