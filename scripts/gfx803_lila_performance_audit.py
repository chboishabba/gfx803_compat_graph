#!/usr/bin/env python3
"""Offline timing audit for a retained persistent performance refusal.

Host spans are not GPU completion evidence. Nested and cross-process work
must not be summed as elapsed wall time. No runtime imports or lease writes.
"""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def union_ns(intervals):
    total = 0
    end = None
    for lo, hi in sorted(intervals):
        if end is None or lo > end:
            total += hi - lo
            end = hi
        elif hi > end:
            total += hi - end
            end = hi
    return total


def audit(root, log, phase):
    root = root.resolve(strict=True)
    refusal = root / (phase + '.performance-refusal.json')
    rr = read(refusal)
    native = root / (phase + '.native.json')
    returned = read(root / (phase + '.returned.json'))
    if (rr['schema'] != 'x369.persistent-performance-refusal.v1'
            or rr['phase'] != phase or rr['passed'] is not False
            or rr['checkpoint_written'] is not False
            or rr['plan_sha256'] != digest(root / 'plan.json')
            or rr['native_sha256'] != digest(native)
            or returned['artifact_sha256'] != digest(refusal)
            or returned['disposition'] != 'performance_refused'
            or returned['pid'] != rr['pid']
            or returned['native_pid'] != rr['native_pid']
            or returned['session'] != rr['session']):
        raise ValueError('performance refusal identity mismatch')
    rows = rr['trace']
    if [r['step'] for r in rows] != list(range(rr['start'] + 1, rr['end'] + 1)):
        raise ValueError('incomplete charged trace')
    seconds = sum(r['seconds'] for r in rows)
    tokens = sum(r['target_tokens'] for r in rows)
    if not (math.isfinite(seconds) and seconds > 0 and tokens > 0
            and math.isclose(seconds, rr['seconds'], rel_tol=1e-9)
            and tokens == rr['target_tokens']
            and 0 < tokens / seconds < rr['floor']):
        raise ValueError('inconsistent charged trace')
    setup = sum(r.get('resident_setup_seconds', 0) for r in rows)
    close = sum(r.get('resident_close_seconds', 0) for r in rows)
    guard = sum(r.get('source_guard_seconds', 0) for r in rows)
    if not all(math.isfinite(x) and x >= 0 for x in (setup, close, guard)) or setup + close > seconds:
        raise ValueError('invalid timing components')
    pids = {rr['pid'], rr['native_pid']}
    pending = {}
    intervals = defaultdict(list)
    unmatched = 0
    parsed = 0
    with log.open(errors='replace') as stream:
        for line in stream:
            try:
                q = json.loads(line)
                schema = q.get('schema')
                if schema not in ('x369.stage.v1', 'dashi.vulkan.setup.v1') or q.get('pid') not in pids:
                    continue
                event = q['event']
                if event not in ('begin', 'end', 'error'):
                    continue
                ident = q['span_id'] if schema == 'x369.stage.v1' else q['start_ns']
                key = (q['pid'], schema, q['stage'], ident)
                t = q['monotonic_ns']
                if type(t) is not int or t < 0:
                    raise ValueError('invalid clock')
            except (ValueError, TypeError, KeyError, AttributeError):
                continue
            parsed += 1
            if event == 'begin':
                if key in pending:
                    raise ValueError('duplicate trace span start')
                pending[key] = t
            else:
                start = pending.pop(key, None)
                if start is None:
                    unmatched += 1
                    continue
                if t < start:
                    raise ValueError('negative trace span')
                if event == 'error':
                    unmatched += 1
                    continue
                intervals[key[:3]].append((start, t))
    stage_rows = []
    for (pid, schema, stage), spans in intervals.items():
        stage_rows.append(dict(pid=pid, owner='hip' if pid == rr['pid'] else 'vulkan',
            schema=schema, stage=stage, count=len(spans),
            summed_seconds=sum(hi-lo for lo, hi in spans)/1e9,
            union_seconds=union_ns(spans)/1e9))
    stage_rows.sort(key=lambda x: (-x['union_seconds'], x['owner'], x['stage']))
    budget = tokens / rr['floor']
    return dict(schema='gfx803.lila.performance-audit.v1', phase=phase,
        plan_sha256=rr['plan_sha256'], refusal_sha256=digest(refusal), log_sha256=digest(log),
        tokens=tokens, charged_seconds=seconds, target_tok_s=tokens/seconds,
        floor=rr['floor'], budget_seconds=budget, shortfall_seconds=seconds-budget,
        setup_seconds=setup, close_seconds=close, remaining_charged_seconds=seconds-setup-close,
        reported_source_guard_seconds=guard, setup_budget_if_other_costs_fixed=budget-seconds+setup,
        steps=[{k:r[k] for k in ('step','target_tokens','seconds','resident_setup_seconds',
                                 'resident_close_seconds','source_guard_seconds','native_seconds') if k in r} for r in rows],
        matched_trace_spans=sum(map(len, intervals.values())), trace_events=parsed,
        incomplete_or_error_spans=unmatched+len(pending), stages=stage_rows,
        trace_scope='host intervals per stage; nested stages overlap; no cross-owner or cross-stage sum',
        gpu_executed=False, lease_modified=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run', type=Path, required=True)
    p.add_argument('--log', type=Path, required=True)
    p.add_argument('--phase', choices=('uninterrupted','split12','split16'), default='uninterrupted')
    a = p.parse_args()
    print(json.dumps(audit(a.run, a.log, a.phase), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
