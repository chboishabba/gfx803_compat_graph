#!/usr/bin/env python3
"""Abstract HIQ publication/retirement contract. CPU-only."""
from dataclasses import dataclass, field
@dataclass(frozen=True)
class Allocation:
    boot:str
    device:str
    generation:int
    serial:int
    kind:str

@dataclass
class Lifetime:
    owned:set=field(default_factory=set)
    exposed:set=field(default_factory=set)
    retired:set=field(default_factory=set)
    pending:set=field(default_factory=set)
    failed:bool=False
    dirty:set=field(default_factory=set)
    unpublished:set=field(default_factory=set)
    active_hqd:set=field(default_factory=set)
    def reserve(self,a):
        if a in self.owned or a in self.retired: raise ValueError("allocation reused")
        self.owned.add(a)
    def load_hqd(self,refs,rc):
        refs=set(refs)
        if self.failed or self.active_hqd or not refs or not refs<=self.owned or refs&self.retired:
            raise ValueError("invalid HQD load")
        if type(rc) is not int: raise ValueError("invalid load return")
        # Even a failed register-programming operation may expose backing.
        self.exposed.update(refs)
        self.active_hqd.update(refs)
        if rc: self.failed=True
    def destroy_hqd(self,rc,*,inactive_observed):
        if type(rc) is not int or rc or inactive_observed is not True:
            self.failed=True
            return False
        self.active_hqd.clear()
        return True
    def rollback(self,*,unpublished_verified):
        if unpublished_verified is not True:
            return False
        if not self.dirty<=self.unpublished: return False
        self.dirty.clear()
        return True
    def prepare(self,refs):
        refs=set(refs)
        if self.failed or self.pending or self.dirty or not refs or not refs<=self.owned or refs&self.retired:
            raise ValueError("invalid preparation")
        self.pending=refs
    def submit(self,rc,published):
        if not self.pending: raise ValueError("no prepared packet")
        if type(rc) is not int or (published is not True and published is not False and published is not None): raise ValueError("invalid outcome")
        if published is not False: self.exposed.update(self.pending)
        else: self.unpublished.update(self.pending)
        if rc or published is not True: self.failed=True
        if rc or published is not True:
            self.dirty.update(self.pending)
        self.pending.clear()
    def complete_unknown(self,refs,*,retirement_verified):
        refs=set(refs)
        if retirement_verified is not True or not refs or not refs<=self.dirty or refs&self.active_hqd:
            return False
        self.dirty.difference_update(refs)
        self.retired.update(refs)
        return True
    def retire(self,refs,*,dma_stopped):
        refs=set(refs)
        if dma_stopped is not True or not refs<=self.owned or refs&(self.pending|self.dirty|self.active_hqd):
            return False
        self.retired.update(refs)
        return True
    def free(self,a):
        if a not in self.owned or a in (self.pending|self.dirty|self.active_hqd) or (a in self.exposed and a not in self.retired):
            return False
        self.owned.remove(a)
        self.retired.add(a) # tombstone prevents identity reuse
        return True

def preemption(unmap_rc,query_rc,wait_rc,hiq_ok,sdma_ok):
    """Return first error; no completion proof from submit alone."""
    for phase,rc in (("unmap",unmap_rc),("query",query_rc),("wait",wait_rc)):
        if rc: return dict(phase=phase,rc=rc,runlist_retired=False)
    if not hiq_ok or not sdma_ok:
        return dict(phase="engine_check",rc=-62,runlist_retired=False)
    return dict(phase="complete",rc=0,runlist_retired=True)

@dataclass(frozen=True)
class QueryWitness:
    """Abstract per-attempt identity, not a claim that hardware emits this ID."""
    allocation: Allocation
    attempt: int
    submit_rc: int
    observed_value: int
    origin_attempt: int | None
    origin_allocation: Allocation | None
    published: bool | None
    write_ack: bool | None

def query_outcome(w):
    # Fixed hardware token is not a unique attempt identifier.
    if w.submit_rc != 0:
        return "submission_failed"
    if w.published is not True:
        return "publication_unobserved"
    if w.observed_value != 100:
        return "expected_value_not_observed"
    if (w.origin_attempt != w.attempt or w.origin_allocation != w.allocation
            or w.write_ack is not True):
        return "matching_value_origin_unproved"
    return "scoped_ack_observed"
