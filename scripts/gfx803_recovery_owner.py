#!/usr/bin/env python3
"""CPU-only lifetime owner across reset generations, not a kernel fix.

Retirement claims are externally supplied assertions: they are not authenticated
device observations. Nothing here calls HIP, KFD, IOCTLs or resets hardware.
"""
from dataclasses import dataclass, field
from gfx803_hiq_lifetime import Allocation


@dataclass(frozen=True)
class BackingRange:
    """Physical pool identity plus half-open byte interval, not a GPU VA."""
    pool: str
    start: int
    end: int
    def __post_init__(self):
        if not self.pool or type(self.start) is not int or type(self.end) is not int or not 0<=self.start<self.end:
            raise ValueError("invalid backing range")
    def overlaps(self,other):
        return self.pool==other.pool and self.start<other.end and other.start<self.end

@dataclass
class Record:
    allocation: Allocation
    generation: int
    exposed: bool = False
    hqd_active: bool = False
    packet_dirty: bool = False
    quarantined: bool = False
    retired: bool = False
    freed: bool = False
    backing: BackingRange | None = None

@dataclass
class Owner:
    boot: str
    device: str
    generation: int = 0
    records: dict = field(default_factory=dict)
    quarantined: set = field(default_factory=set)
    released: set = field(default_factory=set)
    device_faulted: bool = False

    def __post_init__(self):
        if not self.boot or not self.device or type(self.generation) is not int or self.generation < 0:
            raise ValueError("invalid owner identity")

    def register(self, a, *, backing=None):
        if not isinstance(a, Allocation) or (a.boot, a.device, a.generation) != (self.boot, self.device, self.generation):
            raise ValueError("allocation does not belong to current owner generation")
        if a in self.records or a in self.released:
            raise ValueError("allocation identity reused")
        if a.serial < 0 or not a.kind:
            raise ValueError("invalid allocation")
        if backing is not None:
            if not isinstance(backing,BackingRange):raise ValueError("invalid backing")
            for row in self.records.values():
                if row.backing is not None and backing.overlaps(row.backing) and not row.freed:
                    raise ValueError("overlapping live backing")
        self.records[a] = Record(a, self.generation, backing=backing)

    def expose(self, a, *, hqd=False, dirty=False):
        if self.device_faulted:
            raise ValueError("faulted owner cannot expose backing")
        row = self.records.get(a)
        if row is None or row.freed or row.retired or row.quarantined:
            raise ValueError("invalid allocation exposure")
        if row.generation!=self.generation:raise ValueError("stale allocation exposure")
        row.exposed = True
        row.hqd_active |= bool(hqd)
        row.packet_dirty |= bool(dirty)

    def fail(self, allocations):
        refs = set(allocations)
        if not refs <= self.records.keys():
            raise ValueError("unowned resource in failure")
        # Validate the complete batch before changing any owner state.
        if any(self.records[a].freed for a in refs):
            raise ValueError("already freed")
        self.device_faulted = True
        for a in refs:
            self.records[a].quarantined = True
        self.quarantined.update(refs)

    def reset(self, new_generation):
        if type(new_generation) is not int or new_generation != self.generation + 1:
            raise ValueError("reset generations must advance exactly once")
        for a, row in self.records.items():
            if not row.freed and (row.exposed or row.hqd_active or row.packet_dirty or row.quarantined):
                row.quarantined = True
                self.quarantined.add(a)
        self.generation = new_generation
        self.device_faulted = False
        # Intentionally retain old-generation records. A new reset does not
        # establish that GPU/DMA references to those allocations ceased.

    def retire(self, a, *, generation, hqd_inactive, pending_packets_retired, dma_stopped):
        row = self.records.get(a)
        if row is None or row.freed or row.retired or generation != row.generation:
            return False
        if hqd_inactive is not True or pending_packets_retired is not True or dma_stopped is not True:
            return False
        row.hqd_active = False
        row.packet_dirty = False
        row.retired = True
        return True

    def free(self, a):
        row = self.records.get(a)
        if row is None or row.freed:
            return False
        if (row.exposed or row.quarantined or row.hqd_active or row.packet_dirty) and not row.retired:
            return False
        row.freed = True
        self.quarantined.discard(a)
        self.released.add(a)
        return True

    def current_admissible(self):
        # Any surviving quarantine, exposed unretired old-generation resource,
        # or failed-owner state blocks promotion. Model does not authenticate
        # external completeness of the actual GPU inventory.
        return (not self.device_faulted and not self.quarantined
                and all(row.freed or (row.generation == self.generation
                        and not row.hqd_active and not row.packet_dirty and not row.exposed)
                        for row in self.records.values()))
