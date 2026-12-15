#!/usr/bin/env python3
"""Offline integration regression for the existing QI owner oracle.

Every evidence field is a supplied abstract premise, not hardware evidence.
This is not a driver, runtime fallback, or deployment qualification.
"""
from dataclasses import dataclass, replace
from itertools import product
from gfx803_qi_owner_model import Ring


@dataclass(frozen=True)
class Cut:
    scope: tuple
    ring: Ring = Ring()
    phase: str = 'owned'
    outcome: str = 'pending'

    def detach(self):
        if self.phase != 'owned' or self.ring.batches:
            return self
        return replace(self, phase='detached', ring=self.ring.submit())

    def event(self, scope, event):
        if scope != self.scope or self.phase != 'detached' or not self.ring.batches:
            return self
        return replace(self, ring=self.ring.step(self.ring.batches[0].ticket, event))

    def reclaim(self):
        if self.phase != 'detached' or not self.ring.batches:
            return self
        batch = self.ring.batches[0]
        if not batch.closed:
            return self
        return replace(self, ring=self.ring.reclaim(),
                       outcome='failed' if batch.failed else 'succeeded')

    def release(self, scope, *, local, host, peer, translation, notifier,
                independent_fallback, terminal):
        # Each flag is abstract positive evidence from the declared scope.
        # Successful QI alone never implies the other physical premises.
        if (self.phase != 'detached' or scope != self.scope or self.ring.batches
                or self.outcome == 'pending'
                or not all(x is True for x in (local, host, peer, translation, notifier))
                or (self.outcome == 'failed' and independent_fallback is not True)
                or type(terminal) is not bool):
            return self
        return replace(self, phase='terminal' if terminal else 'released')

    def can_reconstruct(self, fresh_scope, fresh_admission):
        # Scope: boot, device, retired generation, observed generation, epoch.
        return (self.phase == 'released' and fresh_scope[:2] == self.scope[:2]
                and fresh_scope[2] == fresh_scope[3] > self.scope[3]
                and fresh_scope[4] > self.scope[4] and fresh_admission is True)


def check():
    scope = ('boot', 'device', 0, 0, 0)
    stale = ('boot', 'device', 0, 1, 0)
    initial = Cut(scope)
    good = initial.detach().event(scope, 'write').event(scope, 'last_wait_proof')
    failed = initial.detach().event(scope, 'timeout').event(scope, 'write').event(scope, 'last_wait_proof')
    stalled = initial.detach().event(scope, 'timeout')
    assert stalled.reclaim() == stalled
    assert stalled.event(stale, 'write') == stalled
    assert good.reclaim().outcome == 'succeeded'
    assert failed.reclaim().outcome == 'failed'
    count = 0
    for state, identity, flags in product(
            (initial, initial.detach(), stalled, good, failed, good.reclaim(), failed.reclaim()),
            (scope, stale), product((False, True), repeat=7)):
        local, host, peer, translation, notifier, fallback, terminal = flags
        result = state.release(identity, local=local, host=host, peer=peer,
                               translation=translation, notifier=notifier,
                               independent_fallback=fallback, terminal=terminal)
        accepted = (state.phase == 'detached' and not state.ring.batches
                    and state.outcome != 'pending' and identity == scope
                    and all(flags[:5]) and (state.outcome == 'succeeded' or fallback))
        assert (result.phase in ('released', 'terminal')) == accepted
        if not accepted:
            assert result == state
        assert not result.can_reconstruct(scope, True)
        assert not result.can_reconstruct(('boot', 'device', 1, 1, 1), False)
        assert result.can_reconstruct(('boot', 'device', 1, 1, 1), True) == (accepted and not terminal)
        count += 1
    return count


if __name__ == '__main__':
    print(f'{check()} integrated abstract acceptance cases PASS')
