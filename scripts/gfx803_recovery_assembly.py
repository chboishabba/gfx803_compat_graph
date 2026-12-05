#!/usr/bin/env python3
"""Weld device-wide recovery admission to persistent allocation ownership.

CPU-only supplied-witness contract. The declared universe is NOT authenticated
live resource enumeration. The assembly is the mutation entrypoint; callers
must not modify its public underlying models behind its back.
"""
from copy import deepcopy
from dataclasses import dataclass, field
from gfx803_recovery_device import Device
from gfx803_recovery_owner import Owner

@dataclass(frozen=True)
class RetirementReceipt:
    boot: str
    device: str
    generation: int
    epoch: int
    chain: str | frozenset
    allocations: frozenset
    submission_closed: bool
    hqd_inactive: bool
    pending_packets_retired: bool
    dma_stopped: bool
    mm_access_revoked: bool
    mappings_retired: bool
    identifiers_retired: bool


@dataclass
class Assembly:
    device: Device
    owner: Owner
    chains_to_allocations: dict
    inventory_verified: bool = False
    inventory_epoch: int = 0
    retired_chains: set = field(default_factory=set, init=False)

    def __post_init__(self):
        self.chains_to_allocations = {k: frozenset(v) for k,v in self.chains_to_allocations.items()}
        self._check()
        self.inventory_verified = False

    def _check(self):
        if not self.device.expected or set(self.chains_to_allocations) != set(self.device.expected):
            raise ValueError("allocation coverage must declare every chain")
        if any(not refs for refs in self.chains_to_allocations.values()):
            raise ValueError("every chain needs explicit allocation ownership")
        allocations = [a for refs in self.chains_to_allocations.values() for a in refs]
        if set(allocations) != set(self.owner.records):
            raise ValueError("owner registry and declared allocation universe differ")
        domains = {(c.scope.boot,c.scope.device,c.state.generation)
                   for c in self.device.chains.values()}
        if domains != {(self.owner.boot,self.owner.device,self.owner.generation)}:
            raise ValueError("owner/device domain or reset generation mismatch")

    def verify(self, scope_snapshot, allocation_snapshot, device_epoch, assembly_epoch):
        self.inventory_verified = False
        if assembly_epoch != self.inventory_epoch:
            return False
        if set(allocation_snapshot) != set(self.owner.records):
            return False
        if not self.device.verify_inventory(scope_snapshot,device_epoch):
            return False
        self._check()
        self.inventory_verified = True
        return True

    def admitted(self):
        self._check()
        return (self.inventory_verified and self.device.admitted()
                and not self.retired_chains
                and self.owner.current_admissible())

    def _invalidate(self):
        self.inventory_verified = False
        self.device.inventory_verified = False
        self.inventory_epoch += 1

    def apply(self, chain, event):
        if chain in self.retired_chains:
            return False
        staged_device = deepcopy(self.device)
        staged_owner = deepcopy(self.owner)
        if not staged_device.apply(chain,event):
            return False
        if staged_device.faulted:
            # Conservative: all potentially owned DMA objects in this recovery
            # domain are retained, not just the node reporting failure.
            outstanding = {a for a,row in staged_owner.records.items() if not row.freed}
            if outstanding:
                staged_owner.fail(outstanding)
            else:
                staged_owner.device_faulted = True
        self.device, self.owner = staged_device, staged_owner
        self._invalidate()
        return True

    def reset(self, seq):
        self._check()
        staged_device = deepcopy(self.device)
        staged_owner = deepcopy(self.owner)
        if not staged_device.reset(seq):
            return False
        staged_owner.reset(staged_device.chains[next(iter(staged_device.expected))].state.generation)
        self.device, self.owner = staged_device, staged_owner
        self._invalidate()
        return True

    def invalidate_all(self, rid, seq):
        self._check()
        staged_device = deepcopy(self.device)
        staged_owner = deepcopy(self.owner)
        if not staged_device.invalidate_all(rid,seq):
            return False
        outstanding = {a for a,row in staged_owner.records.items()
                       if not row.freed and (row.exposed or row.hqd_active or row.packet_dirty)}
        if outstanding:
            staged_owner.fail(outstanding)
        self.device, self.owner = staged_device, staged_owner
        self._invalidate()
        return True

    def exposed(self, a, *, hqd=False, dirty=False):
        self.owner.expose(a,hqd=hqd,dirty=dirty)
        self._invalidate()

    def retirement_closure(self, chains):
        """Least closed component of the declared bipartite reference graph."""
        self._check()
        selected = set(chains)
        if not selected or not selected <= self.chains_to_allocations.keys():
            raise ValueError("unknown or empty retirement scope")
        while True:
            refs = set().union(*(self.chains_to_allocations[k] for k in selected))
            expanded = selected | {k for k,v in self.chains_to_allocations.items() if refs.intersection(v)}
            if expanded == selected:
                return frozenset(selected), frozenset(refs)
            selected = expanded

    def retire(self, a, **kwargs):
        # Legacy assembly entrypoint is deliberately non-authorizing.
        return False

    def free(self, a):
        # Declared resources may only be released by the complete transaction.
        return False

    def retire_transaction(self, receipt):
        """Atomic model retirement of an exact closed component.

        Supplied witnesses are not authenticated hardware observations.
        No partial release, implicit expansion of the receipt, or reuse of
        retired chain identities is permitted.
        """
        self._check()
        if not isinstance(receipt, RetirementReceipt):
            return False
        if (receipt.boot, receipt.device, receipt.epoch) != (self.owner.boot, self.owner.device, self.inventory_epoch):
            return False
        selected = frozenset({receipt.chain}) if isinstance(receipt.chain,str) else receipt.chain
        if not isinstance(selected,frozenset) or not selected or not selected <= self.chains_to_allocations.keys():
            return False
        closed, refs = self.retirement_closure(selected)
        if selected != closed or receipt.allocations != refs or selected & self.retired_chains:
            return False
        if not all(v is True for v in (receipt.submission_closed, receipt.hqd_inactive,
                receipt.pending_packets_retired, receipt.dma_stopped, receipt.mm_access_revoked,
                receipt.mappings_retired, receipt.identifiers_retired)):
            return False
        staged = deepcopy(self.owner)
        for a in refs:
            row = staged.records[a]
            if row.freed or row.generation != receipt.generation:
                return False
            if not row.retired and not staged.retire(a, generation=receipt.generation,
                    hqd_inactive=True, pending_packets_retired=True, dma_stopped=True):
                return False
        for a in refs:
            if not staged.free(a):
                return False
        self.owner = staged
        self.retired_chains.update(selected)
        self._invalidate()
        return True

    def rebind(self,chain,scope):
        if chain in self.retired_chains:
            raise ValueError("retired chain requires fresh ownership inventory")
        self.device.rebind(chain,scope)
        self._invalidate()
