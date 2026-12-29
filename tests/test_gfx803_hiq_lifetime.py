import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_hiq_lifetime import Allocation,Lifetime,preemption

class HIQ(unittest.TestCase):
    def setUp(self):
        self.a=Allocation("boot","gpu",1,1,"IB")
        self.m=Lifetime(); self.m.reserve(self.a)
    def test_pending(self):
        self.m.prepare([self.a]); self.assertFalse(self.m.free(self.a))
    def test_unknown_publication(self):
        self.m.prepare([self.a]); self.m.submit(-5,None)
        self.assertFalse(self.m.free(self.a))
    def test_unpublished(self):
        self.m.prepare([self.a]); self.m.submit(-5,False)
        self.assertFalse(self.m.free(self.a))
        self.assertTrue(self.m.rollback(unpublished_verified=True))
        self.assertTrue(self.m.free(self.a))
    def test_retire(self):
        self.m.prepare([self.a]); self.m.submit(0,True)
        self.assertFalse(self.m.free(self.a))
        self.assertFalse(self.m.retire([self.a],dma_stopped=False))
        self.assertTrue(self.m.retire([self.a],dma_stopped=True))
        self.assertTrue(self.m.free(self.a))
        with self.assertRaises(ValueError): self.m.reserve(self.a)
    def test_wrong_generation(self):
        other=Allocation("boot","gpu",2,1,"IB")
        self.assertFalse(self.m.retire([other],dma_stopped=True))
    def test_query_error_not_timeout(self):
        self.assertEqual(preemption(0,-12,-62,True,True),dict(phase="query",rc=-12,runlist_retired=False))
    def test_fence_not_enough(self):
        self.assertFalse(preemption(0,0,0,False,True)["runlist_retired"])
        self.assertTrue(preemption(0,0,0,True,True)["runlist_retired"])
    def test_load_exposes_before_packet(self):
        self.m.load_hqd([self.a],0)
        self.assertFalse(self.m.free(self.a))
        self.assertFalse(self.m.retire([self.a],dma_stopped=True))
    def test_destroy_timeout(self):
        self.m.load_hqd([self.a],0)
        self.assertFalse(self.m.destroy_hqd(-62,inactive_observed=False))
        self.assertFalse(self.m.free(self.a))
    def test_destroy_then_retire(self):
        self.m.load_hqd([self.a],0)
        self.assertTrue(self.m.destroy_hqd(0,inactive_observed=True))
        self.assertFalse(self.m.free(self.a))
        self.assertTrue(self.m.retire([self.a],dma_stopped=True))
        self.assertTrue(self.m.free(self.a))
    def test_failed_load_may_expose(self):
        self.m.load_hqd([self.a],-5)
        self.assertFalse(self.m.free(self.a))
    def test_rollback_not_retirement(self):
        self.m.prepare([self.a]); self.m.submit(-5,None)
        self.assertFalse(self.m.rollback(unpublished_verified=True))
        self.assertFalse(self.m.free(self.a))
        self.assertTrue(self.m.complete_unknown([self.a],retirement_verified=True))
        self.assertTrue(self.m.free(self.a))
    def test_unknown_publication_never_rolls_back(self):
        self.m.prepare([self.a]); self.m.submit(-5,None)
        self.assertFalse(self.m.rollback(unpublished_verified=True))
        self.assertFalse(self.m.retire([self.a],dma_stopped=True))
    def test_known_unpublished_rollback(self):
        self.m.prepare([self.a]); self.m.submit(-5,False)
        self.assertTrue(self.m.rollback(unpublished_verified=True))
        self.assertTrue(self.m.free(self.a))
