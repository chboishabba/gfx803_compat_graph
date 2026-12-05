import sys
from pathlib import Path
from dataclasses import replace
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_recovery_device import Device
from gfx803_recovery_witness import Scope, Recovery
from gfx803_recovery_evidence import evidence

class DeviceTests(unittest.TestCase):
    def setUp(self):
        s=Scope("boot","gpu",7,"vm","q","bo","back","pte","f","gfx","compute")
        self.a=Recovery(s,nodes=("n",))
        self.b=Recovery(replace(s,pasid=8,queue="q2",graphics_context="gfx2",compute_context="compute2"),nodes=("n",))
        self.d=Device({"a":self.a,"b":self.b},frozenset(("a","b")))
        self.seq=0
    def send(self,c,kind,**kw):
        self.seq+=1
        r=self.d.chains[c]
        return self.d.apply(c,dict(kind=kind,scope=r.scope,generation=r.state.generation,
            epoch=r.epoch,seq=self.seq,rc=0,**kw))
    def healthy(self,c):
        for k in ("hardware","start","writer_release","map_queue","invalidation_complete",
                  "backing","mapping","fence","kfd_resume","graphics","compute","admit"):
            self.assertTrue(self.send(c,k,**({"node":"n"} if k in ("start","map_queue") else {})),k)
    def test_missing_chain(self):
        with self.assertRaises(ValueError): Device({"a":self.a},frozenset(("a","b")))
    def test_no_partial_admission(self):
        self.healthy("a")
        self.d.verify_inventory(self.d.snapshot(),0)
        self.assertFalse(self.d.admitted())
    def test_complete(self):
        self.healthy("a"); self.healthy("b")
        self.assertFalse(self.d.admitted())
        self.assertTrue(self.d.verify_inventory(self.d.snapshot(),0))
        self.assertTrue(self.d.admitted())
    def test_inventory_subset(self):
        self.assertFalse(self.d.verify_inventory({"a":self.a.scope},0))
    def test_reset_revokes(self):
        self.healthy("a"); self.healthy("b"); self.d.verify_inventory(self.d.snapshot(),0)
        self.assertTrue(self.d.reset(self.seq+1))
        self.assertFalse(self.d.admitted())
        self.assertFalse(self.d.verify_inventory(self.d.snapshot(),0))
    def test_global_invalidation(self):
        self.healthy("a"); self.healthy("b"); self.d.verify_inventory(self.d.snapshot(),0)
        self.assertTrue(self.d.invalidate_all("range",self.seq+1))
        self.assertFalse(self.d.admitted())
        self.assertTrue(all(r.pending=={"range"} for r in self.d.chains.values()))
    def test_mixed_device(self):
        with self.assertRaises(ValueError):
            Device({"a":self.a,"b":Recovery(replace(self.b.scope,device="other"),nodes=("n",))},frozenset(("a","b")))
    def test_no_historical_readiness(self):
        r=evidence([],[])
        self.assertEqual(r["readiness_witnesses"],[])
        self.assertFalse(r["device_recovery_proven"])
