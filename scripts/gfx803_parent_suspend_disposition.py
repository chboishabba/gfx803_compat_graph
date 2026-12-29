"""Offline parent PM disposition checks, composed with the shared owner ledger.

All evidence is supplied abstractly. No device operations, native PM return
values, release authorization or physical qualification are produced.
Scope: bare-metal VI, not the VF, already-off or mandatory remove paths.
"""
from dataclasses import dataclass
from itertools import product
from gfx803_shared_suspension_model import Ledger, Owner


@dataclass(frozen=True)
class Stop:
    owner: Owner
    mode: str
    initialized: bool
    acquired: bool
    result: int

    def valid(self):
        return (self.owner.purpose == 'pm'
                and self.mode in ('system', 'runtime', 's0ix')
                and type(self.initialized) is bool
                and type(self.acquired) is bool
                and self.acquired == (self.initialized and self.mode == 'system')
                and type(self.result) is int and self.result <= 0
                and (self.initialized or self.result == 0))


def observe(ledger, stop):
    """Join the observed conditional acquisition and stop outcome once."""
    if not stop.valid() or stop.owner in ledger.spent or stop.owner in dict(ledger.pending):
        return None
    if not stop.acquired:
        return ledger
    return ledger.acquire(stop.owner).report(stop.owner, 'failed' if stop.result else 'stopped')


@dataclass(frozen=True)
class Evidence:
    owner: Owner
    closed: bool
    fresh: bool
    parent_restored: bool
    global_ready: bool
    terminal: bool


def assess(ledger, stop, evidence):
    """Classify receipt only; an unresolved or terminal cut is not PM success.

    Ledger changes are abstract discharge, not a native decrement. A zero
    count is insufficient to qualify restoration. This function is not a
    PM implementation or permission to resume queues.
    """
    if not stop.valid() or stop.owner in ledger.spent:
        return ledger, 'invalid'
    expected = 'failed' if stop.result else 'stopped'
    present = dict(ledger.pending).get(stop.owner)
    if present != (expected if stop.acquired else None):
        return ledger, 'invalid'
    if stop.result == 0:
        return ledger, 'stop-stage-only'
    if evidence.owner != stop.owner or evidence.closed is not True:
        return ledger, 'unresolved'
    if type(evidence.terminal) is not bool:
        return ledger, 'unresolved'
    if not evidence.terminal and not all(x is True for x in (
            evidence.fresh, evidence.parent_restored, evidence.global_ready)):
        return ledger, 'unresolved'
    if stop.acquired:
        after, _ = ledger.discharge(stop.owner, evidence.owner, closed=True,
                                    fresh=evidence.fresh, terminal=evidence.terminal)
        if after == ledger:
            return ledger, 'invalid'
    else:
        after = ledger
    return after, 'terminal-not-pm-return' if evidence.terminal else 'restored-error-candidate'


def check():
    owner = Owner('A', 4, 'pm')
    other = Owner('B', 4, 'reset')
    stale = Owner('A', 3, 'pm')
    bases = (Ledger(), Ledger().acquire(other).report(other, 'failed'))
    decisions = 0
    invalid = 0
    for base, mode, init, acquired, result in product(
            bases, ('system', 'runtime', 's0ix'), (False, True),
            (False, True), (0, -5, -16)):
        stop = Stop(owner, mode, init, acquired, result)
        ledger = observe(base, stop)
        valid = acquired == (init and mode == 'system') and (init or result == 0)
        assert (ledger is not None) == valid
        if not valid:
            invalid += 1
            continue
        assert ledger.count == base.count + int(acquired)
        if acquired:
            assert observe(ledger, stop) is None
        for witness, flags in product((owner, other, stale), product((False, True), repeat=5)):
            e = Evidence(witness, *flags)
            after, disposition = assess(ledger, stop, e)
            closed, fresh, restored, ready, terminal = flags
            qualifies = (result != 0 and witness == owner and closed
                         and (terminal or (fresh and restored and ready)))
            if result == 0:
                expected = 'stop-stage-only'
            elif not qualifies:
                expected = 'unresolved'
            elif terminal:
                expected = 'terminal-not-pm-return'
            else:
                expected = 'restored-error-candidate'
            assert disposition == expected
            assert after.count == ledger.count - int(qualifies and acquired)
            assert all(dict(after.pending)[k] == v for k, v in base.pending)
            if qualifies and acquired:
                assert owner in after.spent
                assert assess(after, stop, e) == (after, 'invalid')
            else:
                assert after == ledger
            decisions += 1
    return decisions, invalid


if __name__ == '__main__':
    decisions, invalid = check()
    print(f'{decisions} parent disposition cases; {invalid} invalid ingress cases PASS')
