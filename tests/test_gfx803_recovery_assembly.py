import sys
from pathlib import Path
from dataclasses import replace
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_hiq_lifetime import Allocation
from gfx803_recovery_device import Device
from gfx803_recovery_owner import Owner
from gfx803_recovery_witness import Scope,Recovery
from gfx803_recovery_assembly import Assembly

class WeldTests(unittest.TestCase):
    def setUp(self):
        scope=Scope("boot","gpu",7,"vm","q","bo","back","pte","f","gfx","compute")
        self.scopes={"a":scope,"b":replace(scope,pasid=8,queue="q2",
            graphics_context="gfx2",compute_context="compute2")}
        self.device=Device({k:Recovery(v,nodes=("node",)) for k,v in self.scopes.items()},
                           frozenset(self.scopes))
        self.owner=Owner("boot","gpu")
        self.aa=Allocation("boot","gpu",0,1,"mqd")
        self.bb=Allocation("boot","gpu",0,2,"ib")
        self.owner.register(self.aa);self.owner.register(self.bb)
        self.a=Assembly(self.device,self.owner,{"a":(self.aa,),"b":(self.bb,)})
        self.seq=0
    def send(self,c,kind,**extra):
        self.seq+=1
        r=self.a.device.chains[c]
        e=dict(kind=kind,scope=r.scope,generation=r.state.generation,
               epoch=r.epoch,seq=self.seq,rc=0)
        e.update(extra)
        return self.a.apply(c,e)
    def healthy(self,c):
        for k in ("hardware","start","writer_release","map_queue",
                  "invalidation_complete","backing","mapping","fence",
                  "kfd_resume","graphics","compute","admit"):
            self.assertTrue(self.send(c,k,**({"node":"node"} if k in ("start","map_queue") else {})),k)
    def verify(self):
        return self.a.verify(self.a.device.snapshot(),set(self.a.owner.records),
              self.a.device.inventory_epoch,self.a.inventory_epoch)
    def test_healthy_complete(self):
        self.healthy("a");self.healthy("b")
        self.assertTrue(self.verify());self.assertTrue(self.a.admitted())
    def test_partial_not_admitted(self):
        self.healthy("a")
        self.assertTrue(self.verify());self.assertFalse(self.a.admitted())
    def test_owner_quarantine_vetoes_complete_device(self):
        self.a.exposed(self.aa,hqd=True)
        self.healthy("a");self.healthy("b")
        self.assertTrue(self.verify());self.assertFalse(self.a.admitted())
    def test_owner_retirement_and_free(self):
        self.a.exposed(self.aa,hqd=True)
        self.healthy("a");self.healthy("b")
        self.assertFalse(self.verify() and self.a.admitted())
        self.assertTrue(self.a.retire(self.aa,generation=0,hqd_inactive=True,
            pending_packets_retired=True,dma_stopped=True))
        self.assertTrue(self.a.free(self.aa))
        self.assertTrue(self.verify());self.assertTrue(self.a.admitted())
    def test_missing_allocation(self):
        with self.assertRaises(ValueError):
            Assembly(self.device,self.owner,{"a":(self.aa,),"b":()})
    def test_orphan_allocation(self):
        with self.assertRaises(ValueError):
            Assembly(self.device,self.owner,{"a":(self.aa,),"b":(self.aa,)})
    def test_reset_atomic_and_quarantine(self):
        self.a.exposed(self.aa,hqd=True)
        self.assertTrue(self.a.reset(1))
        self.assertEqual(self.a.owner.generation,1)
        self.assertEqual({r.state.generation for r in self.a.device.chains.values()},{1})
        self.assertIn(self.aa,self.a.owner.quarantined)
        self.assertFalse(self.a.admitted())
    def test_reset_rejects_stale_seq_without_mutation(self):
        self.assertTrue(self.a.reset(1))
        before=(self.a.owner.generation,self.a.inventory_epoch)
        self.assertFalse(self.a.reset(1))
        self.assertEqual((self.a.owner.generation,self.a.inventory_epoch),before)
    def test_device_failure_quarantines_all_owned_allocations(self):
        self.send("a","hardware")
        self.send("a","start",node="node",rc=-5)
        self.assertTrue(self.a.device.faulted)
        self.assertEqual(self.a.owner.quarantined,{self.aa,self.bb})
        self.assertFalse(self.a.admitted())
    def test_inventory_epoch_replay(self):
        self.healthy("a");self.healthy("b");self.assertTrue(self.verify())
        old=self.a.inventory_epoch
        self.a.exposed(self.aa,hqd=True)
        self.assertFalse(self.a.verify(self.a.device.snapshot(),
            set(self.a.owner.records),self.a.device.inventory_epoch,old))
    def test_cross_boot_owner(self):
        self.owner.boot="other"
        with self.assertRaises(ValueError):
            Assembly(self.device,self.owner,{"a":(self.aa,),"b":(self.bb,)})
    def test_invalidation_atomic(self):
        self.healthy("a");self.healthy("b");self.verify()
        self.assertTrue(self.a.invalidate_all("range",self.seq+1))
        self.assertFalse(self.a.admitted())
        self.assertTrue(all(r.pending=={"range"} for r in self.a.device.chains.values()))
