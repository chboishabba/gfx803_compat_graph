#!/usr/bin/env python3
"""CPU-only constructive recovery witness checker, not a kernel implementation.
One declared queue/VM/buffer/fence chain; multiple chains must each be checked.
Evidence is supplied, not authenticated or acquired by this module.
"""
from dataclasses import dataclass, field
from gfx803_recovery_generation import State, certify, admit, reset, fail, invalidate, valid

@dataclass(frozen=True)
class Scope:
    boot: str
    device: str
    pasid: int
    vm: str
    queue: str
    bo: str
    backing: str
    mapping: str
    fence: str
    graphics_context: str
    compute_context: str

@dataclass
class Recovery:
    scope: Scope
    state: State=field(default_factory=State)
    epoch: int=0
    writer: bool=True
    deferred: bool=False
    nodes: tuple=()
    started: set=field(default_factory=set)
    mapped: set=field(default_factory=set)
    quarantined: set=field(default_factory=set)
    pending: set=field(default_factory=set)
    quiesced: bool=False
    old_graphics: set=field(default_factory=set)
    old_compute: set=field(default_factory=set)
    last_seq: int=-1

    def __post_init__(self):
        if not self.nodes or len(set(self.nodes))!=len(self.nodes):
            raise ValueError("explicit nonempty node universe required")
        if any(not isinstance(x,str) or not x for x in self.nodes):
            raise ValueError("node identities required")
        if any(not isinstance(v,str) or not v for k,v in vars(self.scope).items() if k!="pasid"):
            raise ValueError("scope identities required")
        if type(self.scope.pasid) is not int or self.scope.pasid<0:
            raise ValueError("invalid PASID")

    def reject(self):
        self.state=fail(self.state)
        self.quarantined.update(self.started)

    def apply(self,event):
        # A generation alone cannot distinguish invalidation/revalidation
        # within a reset, nor events belonging to another queue/VM.
        if event.get("scope")!=self.scope or event.get("generation")!=self.state.generation or event.get("epoch")!=self.epoch:
            return False
        seq=event.get("seq")
        if type(seq) is not int or seq<=self.last_seq:
            return False
        kind=event.get("kind")
        if self.state.error and kind!="reset":
            return False
        def gate(name):
            self.state=certify(self.state,name,self.state.generation)
            return valid(self.state,name)
        def success():
            return type(event.get("rc")) is int and event["rc"]==0
        ok=False
        if kind=="reset":
            self.old_graphics.add(self.scope.graphics_context)
            self.old_compute.add(self.scope.compute_context)
            self.quarantined.update(self.started)
            self.state=reset(self.state)
            self.epoch+=1
            self.writer=True
            self.deferred=False
            self.started.clear()
            self.mapped.clear()
            self.pending.clear()
            self.quiesced=False
            # A new reset does not prove old DMA ceased.
            ok=True
        elif kind=="hardware":
            ok=success() and gate("hardware")
        elif kind=="dma_retired":
            # Explicit witness covering the exact quarantined universe.
            if success() and set(event.get("nodes",()))==self.quarantined:
                self.quarantined.clear(); ok=True
        elif kind=="start":
            n=event.get("node")
            if n in self.nodes and n not in self.started and not self.quarantined and valid(self.state,"hardware"):
                if not success(): self.reject(); self.quarantined.add(n); ok=True
                else:
                    self.started.add(n)
                    self.deferred=self.writer
                    ok=True
        elif kind=="writer_release":
            if self.writer and self.started==set(self.nodes) and success():
                self.writer=False; ok=True
        elif kind=="map_queue":
            n=event.get("node")
            if not self.writer and n in self.started and n not in self.mapped and not self.quarantined and not self.pending:
                if not success(): self.reject(); ok=True
                else:
                    self.mapped.add(n); ok=True
                    if self.mapped==set(self.nodes):
                        self.deferred=False; gate("queues")
        elif kind=="invalidate_begin":
            rid=event.get("range")
            if isinstance(rid,str) and rid and rid not in self.pending:
                self.state=invalidate(self.state)
                # Backing may itself change during MMU invalidation.
                from dataclasses import replace
                ws=list(self.state.witnesses)
                from gfx803_recovery_generation import GATES
                ws[GATES.index("backing")]=-1
                self.state=replace(self.state,witnesses=tuple(ws))
                self.epoch+=1
                self.pending.add(rid); self.quiesced=False
                self.mapped.clear()
                ok=True
        elif kind=="quiesce":
            if self.pending:
                if not success(): self.reject()
                else: self.quiesced=True
                ok=True
        elif kind=="invalidate_return":
            rid=event.get("range")
            if rid in self.pending:
                if not self.quiesced or not success(): self.reject()
                else: self.pending.remove(rid)
                ok=True
        elif kind=="invalidation_complete":
            ok=not self.pending and success() and gate("invalidation")
        elif kind=="backing":
            ok=not self.quarantined and success() and gate("backing")
        elif kind=="mapping":
            ok=success() and gate("mappings")
        elif kind=="fence":
            ok=success() and gate("fences")
        elif kind=="kfd_resume":
            ok=not self.writer and not self.deferred and not self.pending and not self.quarantined and success() and gate("kfd_resume")
        elif kind=="graphics":
            ok=self.scope.graphics_context not in self.old_graphics and success() and gate("fresh_graphics")
        elif kind=="compute":
            ok=self.scope.compute_context not in self.old_compute and success() and gate("fresh_compute")
        elif kind=="admit":
            self.state=admit(self.state)
            ok=self.state.admitted
        if ok: self.last_seq=seq
        return ok

    def rebind(self,scope):
        # New context/backing identities cannot borrow old readiness.
        if (scope.boot,scope.device,scope.pasid)!=(self.scope.boot,self.scope.device,self.scope.pasid):
            raise ValueError("different recovery domain")
        if not self.writer or self.started or self.state.error:
            raise ValueError("rebind only at beginning of reset")
        if scope.graphics_context in self.old_graphics or scope.compute_context in self.old_compute:
            raise ValueError("stale context")
        if any(not isinstance(v,str) or not v for k,v in vars(scope).items() if k!="pasid"):
            raise ValueError("scope identities required")
        self.scope=scope
        self.epoch+=1
        self.state=State(self.state.generation)
