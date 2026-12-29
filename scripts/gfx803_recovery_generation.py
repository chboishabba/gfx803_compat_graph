#!/usr/bin/env python3
"""Abstract generation-scoped recovery admission; CPU-only, not driver code."""
from dataclasses import dataclass, replace
from collections import deque
import json

# Each obligation represents an independently validated *current-generation*
# witness, not a reset return or a source-reachable operation.
GATES=("hardware","queues","backing","mappings","fences","invalidation","kfd_resume","fresh_graphics","fresh_compute")
DEPENDENCIES={
    "queues":("hardware",),
    "backing":("hardware",),
    "mappings":("backing","invalidation"),
    "fences":("mappings","queues"),
    "kfd_resume":("queues","fences","invalidation"),
    "fresh_graphics":("fences",),
    "fresh_compute":("kfd_resume",),
}
@dataclass(frozen=True)
class State:
    generation:int=0
    witnesses:tuple=(-1,)*len(GATES)
    error:bool=False
    reported_reset_success:bool=False
    admitted:bool=False

def valid(s,gate):
    return s.witnesses[GATES.index(gate)]==s.generation

def ready(s):
    return not s.error and all(valid(s,g) for g in GATES)

def reset(s):
    # Preserve stale witnesses as negative controls; none are current.
    return State(s.generation+1,s.witnesses)

def certify(s,gate,generation):
    if s.error or generation!=s.generation or not all(valid(s,x) for x in DEPENDENCIES.get(gate,())):
        return s
    w=list(s.witnesses); w[GATES.index(gate)]=generation
    return replace(s,witnesses=tuple(w))

def fail(s):
    return replace(s,error=True,admitted=False)

def invalidate(s):
    # Conservative revoke: mapping/fence/queue-dependent work must be
    # revalidated; keep only hardware and backing witness.
    w=tuple(v if g in ("hardware","backing") else -1 for g,v in zip(GATES,s.witnesses))
    return replace(s,witnesses=w,admitted=False)

def admit(s,legacy=False):
    return replace(s,admitted=s.reported_reset_success if legacy else ready(s))

def explore(legacy=False,max_generation=2):
    todo=deque([(State(),())]); seen=set(); bad=None; successes=0
    while todo:
        s,trace=todo.popleft()
        if s in seen: continue
        seen.add(s)
        if s.admitted and not ready(s) and bad is None:
            bad=trace
        if s.admitted and ready(s): successes+=1
        edges=[("reported_reset_success",replace(s,reported_reset_success=True)),
               ("failure",fail(s)),("invalidate",invalidate(s)),("admit",admit(s,legacy))]
        if s.generation<max_generation: edges.append(("reset",reset(s)))
        for g in GATES:
            edges.append(("certify:"+g,certify(s,g,s.generation)))
            edges.append(("stale:"+g,certify(s,g,s.generation-1)))
        for label,n in edges:
            if n not in seen: todo.append((n,trace+(label,)))
    return dict(states=len(seen),valid_admitted_states=successes,unsafe_trace=bad)

if __name__=="__main__":
    # Two generations (0,1) suffice for stale-witness discrimination.
    print(json.dumps(dict(legacy=explore(True,1),checked=explore(False,1),
        scope="abstract finite model; no kernel or hardware acceptance"),indent=2))
