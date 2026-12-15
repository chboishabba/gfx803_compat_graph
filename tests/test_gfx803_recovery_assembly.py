import sys
from pathlib import Path
from dataclasses import replace
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_hiq_lifetime import Allocation
from gfx803_recovery_device import Device
from gfx803_recovery_owner import Owner, BackingRange
from gfx803_recovery_witness import Scope,Recovery
from gfx803_recovery_assembly import (Assembly, RetirementReceipt, PhysicalScope,
    PhysicalWitness, physical_cut_matches, physical_cut_terminal, _PHYSICAL_MECHANISMS)
from itertools import product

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
        self.assertFalse(self.a.retire(self.aa,generation=0,hqd_inactive=True,
            pending_packets_retired=True,dma_stopped=True))
        self.assertFalse(self.a.free(self.aa))
        self.assertTrue(self.a.retire_transaction(self.receipt()))
        self.assertTrue(self.verify());self.assertFalse(self.a.admitted())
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

    def receipt(self, **kw):
        args=dict(boot="boot",device="gpu",generation=0,epoch=self.a.inventory_epoch,
            chain="a",allocations=frozenset({self.aa}),submission_closed=True,
            hqd_inactive=True,pending_packets_retired=True,dma_stopped=True,
            mm_access_revoked=True,mappings_retired=True,identifiers_retired=True)
        args.update(kw)
        chain = args['chain']
        closed = frozenset({chain}) if isinstance(chain, str) else chain
        scope = PhysicalScope(args['boot'], args['device'], args['generation'],
            self.a.owner.generation, args['epoch'], closed, args['allocations'])
        args.setdefault('physical_witnesses', tuple(PhysicalWitness(role, mechanism, scope,
            'synthetic:' + role, True) for role, mechanism in (
            ('writers','all-local-writers-excluded'), ('translation','fresh-asic-completion'),
            ('host','scoped-dma-drain'), ('backing','parent-independent-owner'),
            ('notifier','secondary-access-ceased'))))
        return RetirementReceipt(**args)
    def test_retirement_transaction_missing_witness(self):
        self.a.exposed(self.aa,hqd=True,dirty=True)
        for k in ("submission_closed","hqd_inactive","pending_packets_retired",
                  "dma_stopped","mm_access_revoked","mappings_retired","identifiers_retired"):
            self.assertFalse(self.a.retire_transaction(self.receipt(**{k:False})),k)
            self.assertFalse(self.a.owner.records[self.aa].freed)
            self.assertFalse(self.a.owner.records[self.aa].retired)
    def test_retirement_transaction_scope(self):
        self.a.exposed(self.aa,hqd=True)
        for kw in (dict(boot="foreign"),dict(device="foreign"),dict(generation=1),
                   dict(epoch=self.a.inventory_epoch-1),dict(allocations=frozenset()),
                   dict(allocations=frozenset({self.aa,self.bb})),dict(chain="b")):
            self.assertFalse(self.a.retire_transaction(self.receipt(**kw)))
        self.assertFalse(self.a.owner.records[self.aa].retired)
    def test_retirement_transaction_after_reset(self):
        self.a.exposed(self.aa,hqd=True)
        stale=self.receipt()
        self.assertTrue(self.a.reset(1))
        self.assertFalse(self.a.retire_transaction(stale))
        self.assertFalse(self.a.retire_transaction(self.receipt(generation=1)))
        valid=self.receipt()
        self.assertTrue(self.a.retire_transaction(valid))
        self.assertTrue(self.a.owner.records[self.aa].freed)
        self.assertFalse(self.a.owner.records[self.bb].freed)
        self.assertFalse(self.a.retire_transaction(valid))
        self.assertFalse(self.a.admitted())
    def test_retirement_transaction_no_partial_release(self):
        self.a=Assembly(self.device,self.owner,{"a":(self.aa,self.bb),"b":(self.bb,)})
        self.assertFalse(self.a.retire_transaction(self.receipt()))
        self.assertFalse(self.a.owner.records[self.aa].freed)
        self.assertFalse(self.a.owner.records[self.bb].freed)

    def test_shared_component_atomic(self):
        self.a=Assembly(self.device,self.owner,{"a":(self.aa,self.bb),"b":(self.bb,)})
        self.a.exposed(self.bb,hqd=True)
        chains,refs=self.a.retirement_closure({"a"})
        self.assertEqual(chains,{"a","b"})
        self.assertEqual(refs,{self.aa,self.bb})
        self.assertFalse(self.a.retire_transaction(self.receipt(allocations=refs)))
        self.assertFalse(self.a.free(self.bb))
        self.assertTrue(self.a.retire_transaction(self.receipt(chain=chains,allocations=refs)))
        self.assertTrue(all(row.freed for row in self.a.owner.records.values()))
        self.assertFalse(self.a.admitted())
        self.assertFalse(self.send("a","hardware"))
        with self.assertRaises(ValueError):self.a.rebind("a",self.scopes["a"])

    def test_shared_component_after_reset(self):
        self.a=Assembly(self.device,self.owner,{"a":(self.aa,self.bb),"b":(self.bb,)})
        self.a.exposed(self.bb,hqd=True)
        chains,refs=self.a.retirement_closure({"b"})
        old=self.receipt(chain=chains,allocations=refs)
        self.assertTrue(self.a.reset(1))
        self.assertFalse(self.a.retire_transaction(old))
        self.assertFalse(self.a.retire_transaction(self.receipt(chain=chains,allocations=refs,generation=1)))
        self.assertTrue(self.a.retire_transaction(self.receipt(chain=chains,allocations=refs)))
        self.assertFalse(self.a.admitted())


    def test_software_booleans_no_longer_suffice(self):
        self.a.exposed(self.aa, hqd=True)
        self.assertFalse(self.a.retire_transaction(self.receipt(physical_witnesses=())))
        self.assertFalse(self.a.owner.records[self.aa].freed)

    def test_terminal_host_cut_is_not_reset_or_rebind(self):
        self.a.exposed(self.aa, hqd=True)
        partial = self.receipt()
        terminal = tuple(replace(w, mechanism="terminal-requester-block-drain")
                         if w.role == "host" else w for w in partial.physical_witnesses)
        self.assertFalse(self.a.retire_transaction(replace(partial, physical_witnesses=terminal)))
        receipt = self.receipt(chain=frozenset({"a","b"}),
                               allocations=frozenset({self.aa,self.bb}))
        terminal = tuple(replace(w, mechanism="terminal-requester-block-drain")
                         if w.role == "host" else w for w in receipt.physical_witnesses)
        # Both disconnected components must be covered by the whole-device
        # terminal receipt; the closure of the union is still exact.
        self.assertTrue(self.a.retire_transaction(replace(receipt, physical_witnesses=terminal)))
        self.assertTrue(self.a.terminal_isolated)
        self.assertFalse(self.a.reset(100))
        self.assertFalse(self.send("b", "hardware"))
        self.assertFalse(self.a.admitted())
        with self.assertRaises(ValueError):
            self.a.rebind("b", self.scopes["b"])
        with self.assertRaises(ValueError):
            self.a.exposed(self.bb)


    def fresh_args(self):
        scope = Scope("boot","gpu",7,"vm-new","q-new","bo-new","back-new",
                      "pte-new","f-new","gfx-new","compute-new")
        a = Allocation("boot","gpu",self.a.owner.generation,3,"mqd")
        return dict(scopes={"c":scope}, nodes={"c":("new-node",)},
                    bindings={"c":(a,)}, backing={a:BackingRange("vram",0,4096)},
                    seq=100)

    def test_reconstitution_requires_retirement_and_reset(self):
        self.assertFalse(self.a.reconstitute(**self.fresh_args()))
        self.a.exposed(self.aa,hqd=True)
        self.assertTrue(self.a.reset(1))
        self.seq = 1
        self.assertFalse(self.send("a","hardware"))
        with self.assertRaises(ValueError):
            self.a.rebind("a",self.scopes["a"])
        self.assertFalse(self.a.reconstitute(**self.fresh_args()))
        self.assertTrue(self.a.retire_transaction(self.receipt()))
        self.assertFalse(self.a.reconstitute(**self.fresh_args()))
        self.assertTrue(self.a.retire_transaction(self.receipt(
            chain="b", allocations=frozenset({self.bb}))))
        old_epoch = self.a.inventory_epoch
        args = self.fresh_args()
        stale = dict(args, scopes={"c":replace(args["scopes"]["c"], vm="vm")})
        self.assertFalse(self.a.reconstitute(**stale))
        self.assertEqual(self.a.inventory_epoch,old_epoch)
        self.assertTrue(self.a.reconstitute(**args))
        self.assertEqual(self.a.owner.generation,1)
        self.assertEqual(self.a.owner.released,{self.aa,self.bb})
        self.assertEqual(self.a.device.expected,{"c"})
        self.assertFalse(self.a.admitted())
        self.assertTrue(self.verify())
        self.assertFalse(self.a.admitted())
        self.seq = 100
        for k in ("hardware","start","writer_release","map_queue",
                  "invalidation_complete","backing","mapping","fence",
                  "kfd_resume","graphics","compute","admit"):
            extra = {"node":"new-node"} if k in ("start","map_queue") else {}
            self.assertTrue(self.send("c",k,**extra),k)
        self.assertTrue(self.verify())
        self.assertTrue(self.a.admitted())

    def test_retire_before_reset_is_not_reconstitution(self):
        receipt=self.receipt(chain=frozenset({"a","b"}),
                             allocations=frozenset({self.aa,self.bb}))
        self.assertTrue(self.a.retire_transaction(receipt))
        self.assertFalse(self.a.reconstitute(**self.fresh_args()))

    def test_terminal_cannot_reconstitute(self):
        self.assertTrue(self.a.reset(1))
        receipt=self.receipt(chain=frozenset({"a","b"}),
                             allocations=frozenset({self.aa,self.bb}))
        witnesses=tuple(replace(w,mechanism="permanent-local-inaccessibility")
                        if w.role=="translation" else w
                        for w in receipt.physical_witnesses)
        self.assertTrue(self.a.retire_transaction(replace(receipt,physical_witnesses=witnesses)))
        self.assertFalse(self.a.reconstitute(**self.fresh_args()))

    def test_fresh_backing_inventory_atomic_refusal(self):
        self.assertTrue(self.a.reset(1))
        self.assertTrue(self.a.retire_transaction(self.receipt(
            chain=frozenset({"a","b"}), allocations=frozenset({self.aa,self.bb}))))
        args=self.fresh_args()
        alloc=next(iter(args["backing"]))
        second=Allocation("boot","gpu",1,4,"ib")
        args["bindings"]["c"]=(alloc,second)
        args["backing"][second]=BackingRange("vram",2048,8192)
        epoch=self.a.inventory_epoch
        self.assertFalse(self.a.reconstitute(**args))
        self.assertEqual(self.a.inventory_epoch,epoch)
        self.assertTrue(all(row.freed for row in self.a.owner.records.values()))

    def test_malformed_fresh_scope_refuses_without_mutation(self):
        self.assertTrue(self.a.reset(1))
        self.assertTrue(self.a.retire_transaction(self.receipt(
            chain=frozenset({"a","b"}), allocations=frozenset({self.aa,self.bb}))))
        args = self.fresh_args()
        epoch = self.a.inventory_epoch
        for change in ({"vm":[]}, {"pasid":True}, {"boot":"foreign"}):
            bad = dict(args, scopes={"c":replace(args["scopes"]["c"], **change)})
            self.assertFalse(self.a.reconstitute(**bad))
            self.assertEqual(self.a.inventory_epoch, epoch)
        self.assertTrue(self.a.reconstitute(**args))

    def test_physical_cut_complete_route_and_identity(self):
        scope=PhysicalScope("boot","dev",0,1,4,frozenset({"a","b"}),frozenset({"p","q"}))
        roles=list(_PHYSICAL_MECHANISMS)
        count=0
        for mechanisms in product(*(sorted(_PHYSICAL_MECHANISMS[r]) for r in roles)):
            good=tuple(PhysicalWitness(r,m,scope,"receipt:"+r,True) for r,m in zip(roles,mechanisms))
            self.assertTrue(physical_cut_matches(good,scope))
            self.assertEqual(physical_cut_terminal(good),any("permanent-" in m or "terminal-" in m for m in mechanisms))
            for mask in product((False,True),repeat=len(roles)):
                subset=tuple(w for w,b in zip(good,mask) if b)
                self.assertEqual(physical_cut_matches(subset,scope),all(mask))
                count+=1
            for index in range(len(good)):
                for change in ({"completed":False},{"completed":1},{"source_id":""},
                        {"scope":replace(scope,observed_generation=0)},{"scope":replace(scope,epoch=3)},
                        {"scope":replace(scope,allocations=frozenset({"p"}))},
                        {"mechanism":"software-status"},{"role":roles[(index+1)%len(roles)]}):
                    changed=list(good)
                    changed[index]=replace(changed[index],**change)
                    self.assertFalse(physical_cut_matches(tuple(changed),scope))
                    count+=1
        self.assertEqual(count,288)
