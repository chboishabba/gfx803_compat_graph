import sys
from pathlib import Path
from dataclasses import replace
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_recovery_vm import VMIdentity,VMReceipt,RecoveryEndpoint,GART_STAGES
from gfx803_recovery_assembly import Assembly
from gfx803_recovery_device import Device
from gfx803_recovery_owner import Owner
from gfx803_recovery_witness import Scope,Recovery
from gfx803_hiq_lifetime import Allocation,QueryWitness

class VMTests(unittest.TestCase):
    def setUp(self):
        self.i=VMIdentity("boot","gpu",7,1,"root","back","pte","q")
        self.v=VMReceipt(self.i)
        self.seq=0
    def complete_kind(self,kind):
        if kind=="gart":
            for stage in GART_STAGES:
                self.seq+=1
                self.assertTrue(self.v.observe_gart(stage,identity=self.i,generation=self.v.generation,epoch=self.v.move_epoch,seq=self.seq,verified=True))
            return
        self.seq+=1;f="f"+str(self.seq)
        self.assertTrue(self.v.submit(kind,identity=self.i,generation=self.v.generation,epoch=self.v.move_epoch,seq=self.seq,fence=f))
        self.seq+=1
        self.assertTrue(self.v.complete(identity=self.i,generation=self.v.generation,epoch=self.v.move_epoch,seq=self.seq,fence=f,status=1,origin="hardware"))
    def fill(self):
        for k in ("gart","bo_pte","vm_flush","pasid_map"): self.complete_kind(k)
    def test_complete(self):
        self.fill();self.assertTrue(self.v.admitted())
    def test_submission_not_completion(self):
        self.v.submit("vm_flush",identity=self.i,generation=0,epoch=0,seq=1,fence="f")
        self.assertFalse(self.v.admitted())
    def test_gart_not_vm(self):
        self.complete_kind("gart");self.assertFalse(self.v.admitted())
    def test_old_completion_after_reset(self):
        self.v.submit("vm_flush",identity=self.i,generation=0,epoch=0,seq=1,fence="f")
        self.assertTrue(self.v.reset(1))
        self.assertFalse(self.v.complete(identity=self.i,generation=0,epoch=0,seq=2,fence="f",status=1,origin="hardware"))
    def test_move_revokes(self):
        self.fill();self.v.move(identity=self.i,generation=0);self.assertFalse(self.v.admitted())
    def test_cross_pasid(self):
        self.assertFalse(self.v.submit("gart",identity=replace(self.i,pasid=8),generation=0,epoch=0,seq=1,fence="f"))
    def test_failed_fence(self):
        self.v.submit("vm_flush",identity=self.i,generation=0,epoch=0,seq=1,fence="f")
        self.assertFalse(self.v.complete(identity=self.i,generation=0,epoch=0,seq=2,fence="f",status=-5))
        self.assertFalse(self.v.admitted())
    def test_duplicate_fence(self):
        self.assertTrue(self.v.submit("bo_pte",identity=self.i,generation=0,epoch=0,seq=1,fence="f"))
        self.assertFalse(self.v.submit("bo_pte",identity=self.i,generation=0,epoch=0,seq=2,fence="f"))
    def test_rebind_revokes(self):
        self.fill();self.v.rebind(replace(self.i,root_pd="new"));self.assertFalse(self.v.admitted())
    def test_bad_reset_count(self):
        self.assertFalse(self.v.reset(2))
    def test_bool_return_rejected(self):
        self.assertFalse(self.v.submit("gart",identity=self.i,generation=0,epoch=0,seq=1,fence="f",rc=True))
    def endpoint(self):
        s=Scope("boot","gpu",7,"vm","q","bo","back","pte","f","gfx","compute")
        d=Device({"one":Recovery(s,nodes=("n",))},frozenset({"one"}))
        o=Owner("boot","gpu");a=Allocation("boot","gpu",0,1,"fence");o.register(a)
        return RecoveryEndpoint(Assembly(d,o,{"one":(a,)}),{"one":self.v})
    def test_endpoint_reset_all_three(self):
        ep=self.endpoint();self.assertFalse(ep.admitted());self.assertTrue(ep.reset(1))
        self.assertEqual(ep.vm["one"].generation,1)
        self.assertEqual(ep.assembly.owner.generation,1)
        self.assertFalse(ep.admitted())
    def test_missing_vm_refused(self):
        ep=self.endpoint()
        with self.assertRaises(ValueError):RecoveryEndpoint(ep.assembly,{}).admitted()
    def test_completed_fence_cannot_certify_second_operation(self):
        self.complete_kind("bo_pte")
        self.assertFalse(self.v.submit("bo_pte",identity=self.i,
            generation=0,epoch=0,seq=self.seq+1,fence="f1"))
    def test_external_submission_fail_does_not_admit(self):
        self.assertFalse(self.v.submit("bo_pte",identity=self.i,
            generation=0,epoch=0,seq=1,fence="f",rc=-5))
        self.assertFalse(self.v.admitted())

    def test_pending_then_success(self):
        self.v.submit("vm_flush",identity=self.i,generation=0,epoch=0,seq=1,fence="f")
        self.assertFalse(self.v.complete(identity=self.i,generation=0,epoch=0,seq=2,fence="f",status=0))
        self.assertFalse(self.v.fault)
        self.assertTrue(self.v.complete(identity=self.i,generation=0,epoch=0,seq=3,fence="f",status=1,origin="hardware"))
    def test_forced_not_hardware(self):
        self.v.submit("vm_flush",identity=self.i,generation=0,epoch=0,seq=1,fence="f")
        self.assertFalse(self.v.complete(identity=self.i,generation=0,epoch=0,seq=2,fence="f",status=1,origin="forced"))
        self.assertFalse(self.v.admitted())
    def test_pending_update_revokes(self):
        self.fill()
        self.assertTrue(self.v.submit("bo_pte",identity=self.i,generation=0,epoch=0,seq=self.seq+1,fence="new"))
        self.assertFalse(self.v.admitted())
    def test_query_reset_revokes(self):
        ep=self.endpoint()
        a=next(iter(ep.assembly.owner.records))
        w=QueryWitness(a,1,0,100,1,a,True,True)
        self.assertTrue(ep.observe_query("one",w,epoch=0))
        self.assertTrue(ep.query_ready("one"))
        self.assertTrue(ep.reset(1))
        self.assertFalse(ep.query_ready("one"))
    def test_query_stale_origin(self):
        ep=self.endpoint()
        a=next(iter(ep.assembly.owner.records))
        w=QueryWitness(a,2,0,100,1,a,True,True)
        self.assertFalse(ep.observe_query("one",w,epoch=0))
        self.assertFalse(ep.query_ready("one"))
    def test_query_freed_revokes(self):
        ep=self.endpoint()
        a=next(iter(ep.assembly.owner.records))
        self.assertTrue(ep.observe_query("one",QueryWitness(a,1,0,100,1,a,True,True),epoch=0))
        self.assertTrue(ep.assembly.free(a))
        self.assertFalse(ep.query_ready("one"))

    def test_gart_request_not_completion(self):
        for n,stage in enumerate(GART_STAGES[:-1],1):
            self.assertTrue(self.v.observe_gart(stage,identity=self.i,generation=0,epoch=0,seq=n,verified=True))
        self.assertNotIn("gart",self.v.completed)
    def test_gart_order(self):
        self.assertFalse(self.v.observe_gart("tlb_completion",identity=self.i,generation=0,epoch=0,seq=1,verified=True))
    def test_gart_unknown_visibility(self):
        self.assertTrue(self.v.observe_gart("inventory",identity=self.i,generation=0,epoch=0,seq=1,verified=True))
        self.assertFalse(self.v.observe_gart("pte_write",identity=self.i,generation=0,epoch=0,seq=2,verified=False))
        self.assertTrue(self.v.fault)
    def test_gart_reset(self):
        self.complete_kind("gart")
        self.v.reset(1)
        self.assertEqual(self.v.gart_stages,())
        self.assertNotIn("gart",self.v.completed)
    def test_no_synthetic_gart_fence(self):
        self.assertFalse(self.v.submit("gart",identity=self.i,generation=0,epoch=0,seq=1,fence="f"))
