#!/usr/bin/env python3
"""Weld device-wide recovery admission to persistent allocation ownership.

CPU-only supplied-witness contract. The declared universe is NOT authenticated
live resource enumeration. The assembly is the mutation entrypoint; callers
must not modify its public underlying models behind its back.
"""
from copy import deepcopy
from dataclasses import dataclass, field
from gfx803_recovery_device import Device
from gfx803_recovery_owner import Owner, BackingRange
from gfx803_recovery_witness import Recovery, Scope
from gfx803_recovery_generation import State

@dataclass(frozen=True)
class PhysicalScope:
    boot: str
    device: str
    retired_generation: int
    observed_generation: int
    epoch: int
    chains: frozenset
    allocations: frozenset

@dataclass(frozen=True)
class PhysicalWitness:
    role: str
    mechanism: str
    scope: PhysicalScope
    source_id: str
    completed: bool

# These are supplied model premises, not authenticated observations.
_PHYSICAL_MECHANISMS = {
    "writers": frozenset({"all-local-writers-excluded"}),
    "translation": frozenset({"fresh-asic-completion", "permanent-local-inaccessibility"}),
    "host": frozenset({"scoped-dma-drain", "terminal-requester-block-drain"}),
    "backing": frozenset({"parent-independent-owner"}),
    "notifier": frozenset({"secondary-access-ceased"}),
}

def physical_cut_matches(witnesses, scope):
    if type(witnesses) is not tuple or len(witnesses) != len(_PHYSICAL_MECHANISMS):
        return False
    seen = set()
    for w in witnesses:
        if not isinstance(w, PhysicalWitness) or not isinstance(w.role, str):
            return False
        if (w.role in seen or w.role not in _PHYSICAL_MECHANISMS or
                not isinstance(w.mechanism, str) or
                w.mechanism not in _PHYSICAL_MECHANISMS[w.role] or
                w.scope != scope or w.completed is not True or
                not isinstance(w.source_id, str) or not w.source_id.strip()):
            return False
        seen.add(w.role)
    return seen == set(_PHYSICAL_MECHANISMS)

def physical_cut_terminal(witnesses):
    return any(w.mechanism in ("permanent-local-inaccessibility",
                              "terminal-requester-block-drain") for w in witnesses)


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
    physical_witnesses: tuple = ()


@dataclass
class Assembly:
    device: Device
    owner: Owner
    chains_to_allocations: dict
    inventory_verified: bool = False
    inventory_epoch: int = 0
    retired_chains: set = field(default_factory=set, init=False)
    terminal_isolated: bool = field(default=False, init=False)
    retired_chain_history: set = field(default_factory=set, init=False)
    scope_history: set = field(default_factory=set, init=False)

    def __post_init__(self):
        self.chains_to_allocations = {k: frozenset(v) for k,v in self.chains_to_allocations.items()}
        self._check()
        self.inventory_verified = False
        self.scope_history.update(self.device.snapshot().values())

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
        return (not self.terminal_isolated and self.inventory_verified and self.device.admitted()
                and not self.retired_chains
                and self.owner.current_admissible())

    def _invalidate(self):
        self.inventory_verified = False
        self.device.inventory_verified = False
        self.inventory_epoch += 1

    def apply(self, chain, event):
        if self.terminal_isolated or chain in self.retired_chains:
            return False
        # Reset changes the observation generation, not ownership. Do not
        # start new work over old-generation backing even if a chain's
        # supplied software events appear to clear its quarantine.
        if any(row.generation != self.owner.generation and not row.freed
               for row in self.owner.records.values()):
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
        if self.terminal_isolated:
            return False  # terminal host/local isolation is not a reset recovery path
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
        if self.terminal_isolated:
            return False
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
        if self.terminal_isolated:
            raise ValueError("terminal isolation forbids new exposure")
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
        if type(receipt.generation) is not int or type(receipt.epoch) is not int:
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
        cut_scope = PhysicalScope(self.owner.boot, self.owner.device, receipt.generation,
                                  self.owner.generation, self.inventory_epoch, closed, refs)
        if not physical_cut_matches(receipt.physical_witnesses, cut_scope):
            return False
        terminal = physical_cut_terminal(receipt.physical_witnesses)
        # Terminal requester block or permanent local isolation covers
        # the entire remaining declared device, not a process component.
        if terminal and selected != self.device.expected - self.retired_chains:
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
        self.terminal_isolated |= terminal
        self._invalidate()
        return True

    def rebind(self,chain,scope):
        if self.terminal_isolated:
            raise ValueError("terminally isolated device cannot be rebound")
        if chain in self.retired_chains:
            raise ValueError("retired chain requires fresh ownership inventory")
        if any(row.generation != self.owner.generation and not row.freed
               for row in self.owner.records.values()):
            raise ValueError("old generation backing not retired")
        self.device.rebind(chain,scope)
        self.scope_history.add(scope)
        self._invalidate()

    def reconstitute(self, *, scopes, nodes, bindings, backing, seq):
        """Install a fresh declared generation after complete live retirement.

        All old allocation identities remain tombstoned. No previous gate
        or observation is borrowed. The supplied graph and physical witnesses
        are model premises, not authenticated native observations.
        """
        self._check()
        if (self.terminal_isolated or self.device.faulted or self.owner.device_faulted
                or self.retired_chains != set(self.device.expected)
                or type(seq) is not int or seq <= self.device.last_seq):
            return False
        gen = self.owner.generation
        if any(not row.freed or not row.retired or row.generation >= gen
               for row in self.owner.records.values()):
            return False
        if not all(isinstance(x, dict) for x in (scopes, nodes, bindings, backing)):
            return False
        keys = set(scopes)
        if (not keys or keys != set(nodes) or keys != set(bindings)
                or keys & (self.retired_chain_history | self.retired_chains)
                or any(not isinstance(k, str) or not k for k in keys)):
            return False
        if any(not isinstance(v, Scope) or type(v.pasid) is not int or v.pasid < 0
               or any(not isinstance(x, str) or not x for k, x in vars(v).items()
                      if k != "pasid") for v in scopes.values()):
            return False
        # Identity cookies are distinct from physical ranges and PASID
        # numbers, which may be reused only after retirement.
        history = self.scope_history | set(self.device.snapshot().values())
        fields = ("vm", "queue", "bo", "backing", "mapping", "fence",
                  "graphics_context", "compute_context")
        for name in fields:
            old = {getattr(v, name) for v in history}
            if any(getattr(v, name) in old for v in scopes.values()):
                return False
        try:
            refs = {k: frozenset(bindings[k]) for k in keys}
            if set(backing) != set().union(*refs.values()):
                return False
            if any(not isinstance(v, BackingRange) or not isinstance(v.pool, str)
                   for v in backing.values()):
                return False
            owner = Owner(self.owner.boot, self.owner.device, gen)
            owner.released = self.owner.released | set(self.owner.records)
            for allocation, interval in backing.items():
                owner.register(allocation, backing=interval)
            epoch = max(r.epoch for r in self.device.chains.values()) + 1
            chains = {k: Recovery(scopes[k], state=State(gen), epoch=epoch,
                                  nodes=tuple(nodes[k]), last_seq=seq)
                      for k in keys}
            device = Device(chains, frozenset(keys),
                            inventory_epoch=self.device.inventory_epoch + 1,
                            last_seq=seq)
            candidate = Assembly(device, owner, refs)
        except (ValueError, TypeError, AttributeError):
            return False
        self.retired_chain_history.update(self.retired_chains)
        self.scope_history.update(history)
        self.scope_history.update(scopes.values())
        self.device, self.owner = candidate.device, candidate.owner
        self.chains_to_allocations = candidate.chains_to_allocations
        self.retired_chains.clear()
        self._invalidate()
        return True
