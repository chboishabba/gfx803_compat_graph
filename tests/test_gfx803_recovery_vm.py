import sys
from pathlib import Path
from dataclasses import replace
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_recovery_vm import VMIdentity,VMReceipt,RecoveryEndpoint
from gfx803_recovery_assembly import Assembly
from gfx803_recovery_device import Device
from gfx803_recovery_owner import Owner
from gfx803_recovery_witness import Scope,Recovery
from gfx803_hiq_lifetime import Allocation

class VMTests(unittest.TestCase):
    def setUp(self):
        self.i=VMIdentity("boot","gpu",7,1,"root","back","pte","q")
        self.v=VMReceipt(self.i)
        self.seq=0
    def complete_kind(self,kind):
        self.seq+=1;f="f"+str(self.seq)
        self.assertTrue(self.v.submit(kind,identity=self.i,generation=self.v.generation,epoch=self.v.move_epoch,seq=self.seq,fence=f))
        self.seq+=1
        self.assertTrue(self.v.complete(identity=self.i,generation=self.v.generation,epoch=self.v.move_epoch,seq=self.seq,fence=f,status=0))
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
        self.assertFalse(self.v.complete(identity=self.i,generation=0,epoch=0,seq=2,fence="f",status=0))
    def test_move_revokes(self):
        self.fill();self.v.move(identity=self.i,generation=0);self.assertFalse(self.v.admitted())
    def test_cross_pasid(self):
        self.assertFalse(self.v.submit("gart",identity=replace(self.i,pasid=8),generation=0,epoch=0,seq=1,fence="f"))
    def test_failed_fence(self):
        self.v.submit("vm_flush",identity=self.i,generation=0,epoch=0,seq=1,fence="f")
        self.assertFalse(self.v.complete(identity=self.i,generation=0,epoch=0,seq=2,fence="f",status=-5))
        self.assertFalse(self.v.admitted())
    def test_duplicate_fence(self):
        self.assertTrue(self.v.submit("gart",identity=self.i,generation=0,epoch=0,seq=1,fence="f"))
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
        o=Owner("boot","gpu");a=Allocation("boot","gpu",0,1,"IB");o.register(a)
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
        self.complete_kind("gart")
        self.assertFalse(self.v.submit("bo_pte",identity=self.i,
            generation=0,epoch=0,seq=self.seq+1,fence="f1"))
    def test_external_submission_fail_does_not_admit(self):
        self.assertFalse(self.v.submit("bo_pte",identity=self.i,
            generation=0,epoch=0,seq=1,fence="f",rc=-5))
        self.assertFalse(self.v.admitted())
