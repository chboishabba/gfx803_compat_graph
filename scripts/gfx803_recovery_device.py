#!/usr/bin/env python3
"""Offline device-wide composition of declared recovery witnesses.
A supplied manifest is NOT proof of completeness of the live device.
"""
from dataclasses import dataclass, field
from copy import deepcopy
from gfx803_recovery_witness import Recovery, Scope
from gfx803_recovery_generation import ready

@dataclass
class Device:
    chains: dict
    expected: frozenset
    inventory_epoch: int=0
    last_seq: int=-1
    inventory_verified: bool=False
    faulted: bool=False

    def __post_init__(self):
        if not self.expected or set(self.chains)!=set(self.expected):
            raise ValueError("exact nonempty declared inventory required")
        if len({id(r) for r in self.chains.values()})!=len(self.chains):
            raise ValueError("aliased chain state")
        if not all(isinstance(r,Recovery) for r in self.chains.values()):
            raise ValueError("invalid recovery chain")
        if len({(r.scope.boot,r.scope.device,r.state.generation,r.epoch) for r in self.chains.values()})!=1:
            raise ValueError("mixed device domain")
        if len({r.scope for r in self.chains.values()})!=len(self.chains):
            raise ValueError("duplicate scope")

    def snapshot(self):
        return {k:r.scope for k,r in self.chains.items()}

    def verify_inventory(self, snapshot, epoch):
        # Exact equality, not subset; actual inventory acquisition is external.
        self.inventory_verified=(epoch==self.inventory_epoch and snapshot==self.snapshot())
        return self.inventory_verified

    def admitted(self):
        return (self.inventory_verified and not self.faulted
                and all(r.state.admitted and ready(r.state) and not r.writer
                        and not r.deferred and not r.pending and not r.quarantined
                        and r.mapped==set(r.nodes) for r in self.chains.values())
                and len({r.state.generation for r in self.chains.values()})==1)

    def apply(self, chain, event):
        seq=event.get("seq")
        if type(seq) is not int or seq<=self.last_seq or chain not in self.chains:
            return False
        if self.faulted or event.get("kind") in ("reset","invalidate_begin"):
            return False  # device-wide transition required
        r=self.chains[chain]
        result=r.apply(event)
        if result:
            self.last_seq=seq
            if r.state.error:
                self.faulted=True
                self.inventory_verified=False
        return result

    def reset(self, seq):
        if type(seq) is not int or seq<=self.last_seq: return False
        staged=deepcopy(self.chains)
        for r in staged.values():
            if not r.apply(dict(kind="reset",scope=r.scope,generation=r.state.generation,
                                epoch=r.epoch,seq=seq)):
                return False
        self.chains=staged
        self.last_seq=seq
        self.inventory_epoch+=1
        self.inventory_verified=False
        self.faulted=False
        return True

    def invalidate_all(self, range_id, seq):
        if self.faulted or type(seq) is not int or seq<=self.last_seq: return False
        staged=deepcopy(self.chains)
        for r in staged.values():
            if not r.apply(dict(kind="invalidate_begin",range=range_id,scope=r.scope,
                                generation=r.state.generation,epoch=r.epoch,seq=seq)):
                return False
        self.chains=staged
        self.last_seq=seq
        self.inventory_epoch+=1
        self.inventory_verified=False
        return True

    def rebind(self, chain, scope):
        if self.faulted: raise ValueError("faulted device")
        self.chains[chain].rebind(scope)
        self.inventory_epoch+=1
        self.inventory_verified=False
