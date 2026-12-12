#!/usr/bin/env python3
"""CPU-only QI ownership oracle, not a native driver or DMA witness.

One command + wait per batch; fault recovery may create another wait
with the same status address. A supplied final-write proof is an abstract
premise, not inferred from the status word or a software timeout.
"""
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Batch:
    ticket: int
    failed: bool = False
    faulted: bool = False
    writes: int = 1
    seen: bool = False
    closed: bool = False


@dataclass(frozen=True)
class Ring:
    capacity: int = 7  # small abstract descriptor ring, one slot left empty
    head: int = 0
    tail: int = 0
    next_ticket: int = 1
    batches: tuple = ()

    def submit(self):
        if 2 * len(self.batches) + 2 >= self.capacity:
            return self  # bounded refusal before publication
        return replace(self, head=(self.head + 2) % self.capacity,
                       next_ticket=self.next_ticket + 1,
                       batches=self.batches + (Batch(self.next_ticket),))

    def step(self, ticket, event):
        rows = list(self.batches)
        for i, b in enumerate(rows):
            if b.ticket == ticket:
                break
        else:
            return self  # stale cookie cannot mutate new ownership
        if b.closed:
            return self
        if event == 'timeout':
            b = replace(b, failed=True)
        elif event == 'fault':
            # Conservative abstraction of IQE substitution: another
            # status write may remain possible; no semantic success.
            if b.faulted or b.seen:
                return self
            b = replace(b, failed=True, faulted=True, writes=b.writes + 1)
        elif event == 'write' and b.writes:
            b = replace(b, writes=b.writes - 1, seen=True)
        elif event == 'last_wait_proof' and b.seen and not b.writes:
            # A separately supplied ordered final completion premise.
            b = replace(b, closed=True)
        else:
            return self
        rows[i] = b
        return replace(self, batches=tuple(rows))

    def reclaim(self):
        # Match original contiguous-prefix reclamation, not arbitrary holes.
        n = 0
        for b in self.batches:
            if not b.closed:
                break
            n += 1
        return replace(self, tail=(self.tail + 2*n) % self.capacity,
                       batches=self.batches[n:])

    def invariant(self):
        assert 2*len(self.batches) < self.capacity
        assert self.head == (self.tail + 2*len(self.batches)) % self.capacity
        assert len({b.ticket for b in self.batches}) == len(self.batches)
        assert all(not b.closed or (b.seen and not b.writes) for b in self.batches)
        assert all(b.writes >= 0 for b in self.batches)


def explore(depth=10):
    # Bound ticket allocation and depth; exhaustive for this abstract graph.
    frontier = {Ring()}
    visited = set(frontier)
    transitions = 0
    for _ in range(depth):
        new = set()
        for s in frontier:
            s.invariant()
            choices = [s.submit(), s.reclaim()]
            for b in s.batches:
                choices.extend(s.step(b.ticket, event) for event in
                               ('timeout', 'fault', 'write', 'last_wait_proof'))
            choices.append(s.step(0, 'write'))
            for t in choices:
                t.invariant()
                old = {b.ticket: b for b in s.batches}
                now = {b.ticket: b for b in t.batches}
                assert all(old[k].closed for k in old.keys()-now.keys())
                assert all(not old[k].failed or now[k].failed
                           for k in old.keys() & now.keys())
                transitions += 1
                if t not in visited:
                    new.add(t)
        visited.update(new)
        frontier = new
    return len(visited), transitions


def main():
    s = Ring().submit().submit()
    a, b = (r.ticket for r in s.batches)
    s = s.step(a, 'fault').step(a, 'write')
    assert s.step(a, 'last_wait_proof') == s
    s = s.step(b, 'write').step(b, 'last_wait_proof')
    assert s.reclaim() == s  # later completion cannot pass unresolved prefix
    s = s.step(a, 'write').step(a, 'last_wait_proof')
    assert s.batches[0].failed  # storage closure never converts caller failure
    t = s.reclaim().submit()
    assert t.step(a, 'write') == t  # old ticket is not new authority
    assert len(t.batches) == 1
    s = Ring().submit().step(1, 'timeout')
    assert s.reclaim() == s and s.batches[0].writes == 1
    s = s.step(1, 'fault').step(1, 'write')
    assert s.batches[0].writes == 1 and s.reclaim() == s
    n, transitions = explore()
    print(f'{n} reachable states; {transitions} checked transitions; PASS')
    print('No hardware completion or bounded mandatory fallback established.')


if __name__ == '__main__':
    main()
