#!/usr/bin/env python3
"""Exact finite lock-order model for FMM export; no GPU or kernel access."""
from itertools import permutations

# Both threads take the same aperture mutex. Export's lookup can refuse.
# 'commit' means the ioctl consumes the looked-up handle; 'retire' consumes it.
EXPORT_OLD = ('e_lock', 'lookup', 'e_unlock', 'commit')
EXPORT_NEW = ('e_lock', 'lookup', 'commit', 'e_unlock')
RELEASE = ('r_lock', 'retire', 'r_unlock')


def replay(trace):
    lock = None
    live = True
    looked_up = False
    bad = False
    for event in trace:
        if event.endswith('_lock'):
            if lock is not None:
                return None
            lock = event[0]
        elif event.endswith('_unlock'):
            if lock != event[0]:
                return None
            lock = None
        elif event == 'lookup':
            assert lock == 'e'
            looked_up = live
        elif event == 'retire':
            assert lock == 'r'
            live = False
        elif event == 'commit' and looked_up:
            bad |= not live
    return bad


def enumerate_traces(export):
    valid = []
    for trace in permutations(export + RELEASE):
        if any(tuple(e for e in trace if e in seq) != seq
               for seq in (export, RELEASE)):
            continue
        result = replay(trace)
        if result is not None:
            valid.append((trace, result))
    return valid


def main():
    old, new = map(enumerate_traces, (EXPORT_OLD, EXPORT_NEW))
    assert any(bad for _, bad in old)
    assert all(not bad for _, bad in new)
    # The shared remapper timeout is not a completion. This is the exact
    # missing total-fallback case, not a hardware authentication procedure.
    choices = {'return_success': (False, True, True),
               'return_failure': (True, True, False),
               'retain_and_wait': (True, False, True)}
    assert not any(all(v) for v in choices.values())
    print('old:', len(old), 'valid schedules;', sum(b for _, b in old), 'stale export')
    print('new:', len(new), 'valid schedules;', sum(b for _, b in new), 'stale export')
    print('witness:', next(t for t,b in old if b))
    print('stalled mandatory consumer: no safe bounded legal return among modeled choices')


if __name__ == '__main__':
    main()
