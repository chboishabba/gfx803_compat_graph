import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_recovery_owner import Owner,BackingRange
from gfx803_hiq_lifetime import Allocation

class BackingReuse(unittest.TestCase):
    def setUp(self):
        self.o=Owner("boot","gpu")
        self.a=Allocation("boot","gpu",0,1,"fence")
        self.b=BackingRange("gtt-pool",0,512)
        self.o.register(self.a,backing=self.b)
        self.o.expose(self.a,dirty=True)
        self.o.fail([self.a])
        self.o.reset(1)
        self.new=Allocation("boot","gpu",1,2,"fence")
    def test_failed_teardown_no_reuse(self):
        self.assertFalse(self.o.free(self.a))
        with self.assertRaises(ValueError):self.o.register(self.new,backing=self.b)
    def test_partial_overlap(self):
        with self.assertRaises(ValueError):self.o.register(self.new,backing=BackingRange("gtt-pool",256,768))
    def test_disjoint(self):
        self.o.register(self.new,backing=BackingRange("gtt-pool",512,1024))
    def test_retirement_then_reuse(self):
        self.assertTrue(self.o.retire(self.a,generation=0,hqd_inactive=True,pending_packets_retired=True,dma_stopped=True))
        self.assertTrue(self.o.free(self.a))
        self.o.register(self.new,backing=self.b)
    def test_reset_not_retirement(self):
        self.assertFalse(self.o.retire(self.a,generation=0,hqd_inactive=True,pending_packets_retired=True,dma_stopped=False))
        self.assertFalse(self.o.free(self.a))
