import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from gfx803_hiq_lifetime import Allocation
from gfx803_recovery_owner import Owner

class OwnerTests(unittest.TestCase):
    def setUp(self):
        self.o=Owner("boot","device")
        self.a=Allocation("boot","device",0,1,"hiq-mqd")
        self.o.register(self.a)
    def test_exposure_retained_across_reset(self):
        self.o.expose(self.a,hqd=True)
        self.o.reset(1)
        self.assertIn(self.a,self.o.quarantined)
        self.assertFalse(self.o.free(self.a))
        self.assertFalse(self.o.current_admissible())
    def test_retirement_needs_all_three_witnesses(self):
        self.o.expose(self.a,hqd=True,dirty=True)
        for kw in (dict(hqd_inactive=False,pending_packets_retired=True,dma_stopped=True),
                   dict(hqd_inactive=True,pending_packets_retired=False,dma_stopped=True),
                   dict(hqd_inactive=True,pending_packets_retired=True,dma_stopped=False)):
            self.assertFalse(self.o.retire(self.a,generation=0,**kw))
        self.assertFalse(self.o.free(self.a))
    def test_retirement_releases_quarantine(self):
        self.o.expose(self.a,hqd=True,dirty=True)
        self.o.fail([self.a])
        self.o.reset(1)
        self.assertTrue(self.o.retire(self.a,generation=0,hqd_inactive=True,pending_packets_retired=True,dma_stopped=True))
        self.assertTrue(self.o.free(self.a))
        self.assertTrue(self.o.current_admissible())
    def test_wrong_generation(self):
        self.o.expose(self.a,hqd=True)
        self.o.reset(1)
        self.assertFalse(self.o.retire(self.a,generation=1,hqd_inactive=True,pending_packets_retired=True,dma_stopped=True))
    def test_wrong_owner_rejected(self):
        with self.assertRaises(ValueError):
            self.o.register(Allocation("other","device",0,2,"IB"))
    def test_identity_not_reused(self):
        self.assertTrue(self.o.free(self.a))
        with self.assertRaises(ValueError): self.o.register(self.a)
    def test_reset_step_exact(self):
        with self.assertRaises(ValueError): self.o.reset(2)
        with self.assertRaises(ValueError): self.o.reset(0)
    def test_failure_preserves_owner(self):
        self.o.fail([self.a])
        self.assertFalse(self.o.current_admissible())
        self.assertFalse(self.o.free(self.a))
    def test_exposed_not_running_still_requires_retirement(self):
        self.o.expose(self.a,hqd=False,dirty=False)
        self.assertFalse(self.o.current_admissible())
        self.assertTrue(self.o.retire(self.a,generation=0,
            hqd_inactive=True,pending_packets_retired=True,dma_stopped=True))
        self.assertFalse(self.o.current_admissible())
        self.assertTrue(self.o.free(self.a))
        self.assertTrue(self.o.current_admissible())
