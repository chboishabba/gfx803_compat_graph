import sys
from pathlib import Path
import unittest
from copy import deepcopy
from itertools import combinations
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


def subsets(values):
    return (set(group) for size in range(len(values)+1)
            for group in combinations(values, size))


class AtomicOwnerTests(unittest.TestCase):
    def test_failure_batch_atomicity_exhaustive(self):
        owned = [Allocation('boot', 'device', 0, i, 'BO') for i in range(3)]
        unknown = Allocation('boot', 'device', 0, 3, 'BO')
        cases = 0
        for freed in subsets(owned):
            for selected in subsets(owned + [unknown]):
                for already_faulted in (False, True):
                    owner = Owner('boot', 'device')
                    for item in owned:
                        owner.register(item)
                    for item in freed:
                        self.assertTrue(owner.free(item))
                    if already_faulted:
                        owner.fail(set(owned) - freed)
                    before = deepcopy(owner)
                    if selected & freed or unknown in selected:
                        with self.assertRaises(ValueError):
                            owner.fail(selected)
                        self.assertEqual(owner, before)
                    else:
                        owner.fail(selected)
                        self.assertTrue(owner.device_faulted)
                        self.assertEqual(owner.quarantined, before.quarantined | selected)
                        for item in owned:
                            self.assertEqual(owner.records[item].quarantined,
                                             item in owner.quarantined)
                    cases += 1
        self.assertEqual(cases, 256)

    def test_fault_blocks_unquarantined_exposure(self):
        owner = Owner('boot', 'device')
        a, b = [Allocation('boot', 'device', 0, i, 'BO') for i in range(2)]
        owner.register(a)
        owner.register(b)
        owner.fail({a})
        before = deepcopy(owner)
        with self.assertRaises(ValueError):
            owner.expose(b, hqd=True, dirty=True)
        self.assertEqual(owner, before)
        self.assertFalse(owner.current_admissible())
        owner.reset(1)
        self.assertIn(a, owner.quarantined)
        self.assertFalse(owner.current_admissible())
