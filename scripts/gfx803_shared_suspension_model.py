"""Offline shared-suspension receipt model; never interacts with a driver.

Inputs are abstract evidence. No physical or native acceptance is produced.
The counter is a projection of named obligations, not release authority.
"""
from dataclasses import dataclass, replace
from itertools import product


@dataclass(frozen=True, order=True)
class Owner:
    device: str
    epoch: int
    purpose: str  # pm, reset, remove


@dataclass(frozen=True)
class Ledger:
    pending: tuple = ()  # pairs (Owner, stop outcome)
    spent: frozenset = frozenset()

    @property
    def count(self):
        return len(self.pending)

    def acquire(self, owner):
        if (owner.purpose not in ('pm', 'reset', 'remove') or
                owner in self.spent or any(k == owner for k, _ in self.pending)):
            return self
        return replace(self, pending=self.pending + ((owner, 'pending'),))

    def report(self, owner, outcome):
        if outcome not in ('stopped', 'failed'):
            return self
        return replace(self, pending=tuple(
            (k, outcome if k == owner and old == 'pending' else old)
            for k, old in self.pending))

    def discharge(self, owner, receipt_owner, *, closed, fresh, terminal):
        # A stop result is distinct from a scoped completion premise.
        outcome = dict(self.pending).get(owner)
        if (owner != receipt_owner or outcome not in ('stopped', 'failed') or
                closed is not True or type(terminal) is not bool or
                (owner.purpose == 'remove' and not terminal) or
                (not terminal and fresh is not True)):
            return self, False
        after = replace(self, pending=tuple((k, s) for k, s in self.pending
                                            if k != owner),
                        spent=self.spent | {owner})
        # True marks a candidate global PM resume, not permission to run it.
        # Independent global readiness is still required.
        return after, (owner.purpose == 'pm' and not terminal and after.count == 0)


def check():
    keys = (Owner('A', 0, 'pm'), Owner('B', 0, 'reset'),
            Owner('A', 1, 'remove'))
    states = {Ledger()}
    checked = 0
    for _ in range(8):
        following = set(states)
        for state in states:
            assert state.count == len(dict(state.pending))
            assert not (set(dict(state.pending)) & state.spent)
            for key in keys:
                following.add(state.acquire(key))
                for outcome in ('stopped', 'failed'):
                    following.add(state.report(key, outcome))
                for witness, closed, fresh, terminal in product(
                        keys, (False, True), (False, True), (False, True)):
                    after, resume = state.discharge(key, witness, closed=closed,
                                                    fresh=fresh, terminal=terminal)
                    checked += 1
                    expected = (dict(state.pending).get(key) in ('stopped', 'failed')
                                and key == witness and closed
                                and (terminal or (fresh and key.purpose != 'remove')))
                    assert (after != state) == expected
                    if after != state:
                        assert after.count + 1 == state.count
                        assert after.spent == state.spent | {key}
                        assert key == witness and closed
                        assert dict(state.pending)[key] != 'pending'
                        assert terminal or fresh
                        assert all(dict(after.pending)[k] == v for k, v in state.pending if k != key)
                        assert after.acquire(key) == after
                        assert resume == (key.purpose == 'pm' and not terminal and after.count == 0)
                    else:
                        assert not resume
                    following.add(after)
        if following == states:
            break
        states = following
    # Distinct owner and generation, failed result cannot be overwritten.
    a, b, c = keys
    s = Ledger().acquire(a).acquire(b).report(a, 'failed')
    assert s.report(a, 'stopped') == s
    assert s.discharge(a, c, closed=True, fresh=True, terminal=False) == (s, False)
    t, resume = s.discharge(a, a, closed=True, fresh=True, terminal=False)
    assert t.count == 1 and not resume
    t = t.report(b, 'stopped')
    u, resume = t.discharge(b, b, closed=True, fresh=True, terminal=False)
    assert u.count == 0 and not resume
    return len(states), checked


if __name__ == '__main__':
    states, checked = check()
    print(f'{states} abstract ledger states; {checked} discharge decisions PASS')
