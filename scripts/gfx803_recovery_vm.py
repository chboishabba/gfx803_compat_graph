#!/usr/bin/env python3
"""CPU-only generation-indexed GPUVM completion-witness contract.

External caller-supplied receipts are NOT authenticated kernel observations.
Source geometry: Linux v7.3 amdgpu_vm_bo_update / amdgpu_vm_flush.
"""
from dataclasses import dataclass, field
from copy import deepcopy
from gfx803_hiq_lifetime import QueryWitness, query_outcome

KINDS=frozenset(("gart","bo_pte","vm_flush","pasid_map"))
GART_STAGES=("inventory","pte_write","hdp_visibility","tlb_completion")

@dataclass(frozen=True)
class VMIdentity:
    boot: str
    device: str
    pasid: int
    vmid: int
    root_pd: str
    backing: str
    mapping: str
    queue: str
    def __post_init__(self):
        if any(not getattr(self,k) for k in ("boot","device","root_pd","backing","mapping","queue")):
            raise ValueError("incomplete identity")
        if any(type(getattr(self,k)) is not int or getattr(self,k)<0 for k in ("pasid","vmid")):
            raise ValueError("invalid PASID/VMID")

@dataclass
class VMReceipt:
    identity: VMIdentity
    generation: int=0
    move_epoch: int=0
    last_seq: int=-1
    submitted: dict=field(default_factory=dict)
    completed: set=field(default_factory=set)
    consumed_fences: set=field(default_factory=set)
    fault: bool=False
    gart_stages: tuple=()

    def reset(self, generation):
        if type(generation) is not int or generation!=self.generation+1:
            return False
        self.generation=generation
        self.move_epoch+=1
        self.submitted.clear()
        self.completed.clear()
        self.gart_stages=()
        self.consumed_fences.clear()
        self.fault=False
        return True

    def move(self, *, identity, generation):
        if identity!=self.identity or generation!=self.generation:
            return False
        self.move_epoch+=1
        self.submitted.clear()
        self.completed.clear()
        self.gart_stages=()
        self.consumed_fences.clear()
        return True

    def rebind(self, identity):
        if (identity.boot,identity.device,identity.pasid)!=(self.identity.boot,self.identity.device,self.identity.pasid):
            raise ValueError("rebind crossed domain")
        self.identity=identity
        self.move_epoch+=1
        self.submitted.clear()
        self.completed.clear()
        self.gart_stages=()
        self.consumed_fences.clear()

    def observe_gart(self, stage, *, identity, generation, epoch, seq, verified):
        """CPU programming/visibility receipt, not a fabricated DMA fence."""
        if (identity!=self.identity or generation!=self.generation or epoch!=self.move_epoch
            or self.fault or type(seq) is not int or seq<=self.last_seq
            or len(self.gart_stages)>=len(GART_STAGES)
            or stage!=GART_STAGES[len(self.gart_stages)]):return False
        self.last_seq=seq
        if verified is not True:
            self.fault=True
            return False
        self.gart_stages+=(stage,)
        if self.gart_stages==GART_STAGES:self.completed.add("gart")
        return True

    def submit(self, kind, *, identity, generation, epoch, seq, fence, rc=0):
        if (kind not in KINDS-{"gart"} or identity!=self.identity
            or generation!=self.generation or epoch!=self.move_epoch
            or self.fault or type(seq) is not int or seq<=self.last_seq
            or type(rc) is not int or not isinstance(fence,str) or not fence
            or fence in self.submitted or fence in self.consumed_fences):
            return False
        self.last_seq=seq
        if rc:
            self.fault=True
            return False
        self.completed.discard(kind)
        if kind=="bo_pte":self.completed.difference_update(("vm_flush","pasid_map"))
        self.submitted[fence]=(kind,generation,epoch)
        return True

    def complete(self, *, identity, generation, epoch, seq, fence, status, origin=None):
        if (identity!=self.identity or generation!=self.generation
            or epoch!=self.move_epoch or type(seq) is not int
            or seq<=self.last_seq or type(status) is not int
            or fence not in self.submitted):
            return False
        kind,g,e=self.submitted[fence]
        self.last_seq=seq
        if status==0:
            return False # pending, not failure or completion
        if status!=1 or origin!="hardware":
            self.fault=True
            return False
        if g!=generation or e!=epoch:
            return False
        self.completed.add(kind)
        self.consumed_fences.add(fence)
        del self.submitted[fence]
        return True

    def admitted(self):
        return not self.fault and not self.submitted and KINDS<=self.completed

@dataclass
class RecoveryEndpoint:
    """AND-weld: device, persistent owner, and all scope-bound VM receipts."""
    assembly: object
    vm: dict
    queries: dict=field(default_factory=dict)

    def observe_query(self,key,witness,*,epoch):
        self.check()
        if key not in self.vm or not isinstance(witness,QueryWitness):return False
        chain=self.assembly.device.chains[key]
        a=witness.allocation
        row=self.assembly.owner.records.get(a)
        if (epoch!=chain.epoch or a not in self.assembly.chains_to_allocations[key]
            or row is None or row.freed or row.retired or row.quarantined
            or a.generation!=chain.state.generation or a.kind!="fence"):
            return False
        old=self.queries.get(key)
        if old and witness.attempt<=old[1].attempt:return False
        self.queries[key]=(epoch,witness)
        return query_outcome(witness)=="scoped_ack_observed"

    def query_ready(self,key):
        chain=self.assembly.device.chains[key]
        entry=self.queries.get(key)
        if entry is None:return False
        epoch,w=entry
        a=w.allocation
        row=self.assembly.owner.records.get(a)
        return (epoch==chain.epoch and a.generation==chain.state.generation
                and a in self.assembly.chains_to_allocations[key] and row is not None
                and not (row.freed or row.retired or row.quarantined or row.packet_dirty)
                and query_outcome(w)=="scoped_ack_observed")

    def check(self):
        chains=self.assembly.device.chains
        if not chains or set(chains)!=set(self.vm):
            raise ValueError("VM receipt universe incomplete")
        for key,receipt in self.vm.items():
            scope=chains[key].scope
            if not isinstance(receipt,VMReceipt):
                raise ValueError("wrong VM receipt type")
            i=receipt.identity
            if (i.boot,i.device,i.pasid,i.queue,i.mapping,i.backing)!=(scope.boot,scope.device,scope.pasid,scope.queue,scope.mapping,scope.backing):
                raise ValueError("VM receipt scope mismatch")
            if receipt.generation!=chains[key].state.generation:
                raise ValueError("VM generation mismatch")
        self.assembly._check()

    def admitted(self):
        self.check()
        return (self.assembly.admitted() and all(r.admitted() for r in self.vm.values())
                and all(self.query_ready(k) for k in self.vm))

    def reset(self,seq):
        self.check()
        a=deepcopy(self.assembly)
        v=deepcopy(self.vm)
        if not a.reset(seq):
            return False
        for receipt in v.values():
            if not receipt.reset(receipt.generation+1):
                return False
        staged=RecoveryEndpoint(a,v)
        staged.check()
        self.assembly,self.vm=a,v
        self.queries.clear()
        return True

    def rebind(self,key,scope,identity):
        self.check()
        if key not in self.vm:return False
        a=deepcopy(self.assembly)
        v=deepcopy(self.vm)
        try:
            a.rebind(key,scope)
            v[key].rebind(identity)
            RecoveryEndpoint(a,v).check()
        except (ValueError,KeyError):
            return False
        self.assembly,self.vm=a,v
        self.queries.clear()
        return True
