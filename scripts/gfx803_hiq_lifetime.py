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
    def reserve(self,a):
        if a in self.owned or a in self.retired: raise ValueError("allocation reused")
        self.owned.add(a)
    def prepare(self,refs):
        refs=set(refs)
        if self.failed or self.pending or not refs or not refs<=self.owned or refs&self.retired:
            raise ValueError("invalid preparation")
        self.pending=refs
    def submit(self,rc,published):
        if not self.pending: raise ValueError("no prepared packet")
        if type(rc) is not int or published not in (True,False,None): raise ValueError("invalid outcome")
        if published is not False: self.exposed.update(self.pending)
        if rc or published is not True: self.failed=True
        # Failed submit may leave pending write pointer dirty in real driver.
        self.pending.clear()
    def retire(self,refs,*,dma_stopped):
        refs=set(refs)
        if dma_stopped is not True or not refs<=self.owned or refs&self.pending:
            return False
        self.retired.update(refs)
        return True
    def free(self,a):
        if a not in self.owned or a in self.pending or (a in self.exposed and a not in self.retired):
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
