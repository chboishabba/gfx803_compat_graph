#!/usr/bin/env python3
"""Acquire exact factory fetchgit hashes locally, with resumable verified receipts.
No build, GPU operation, CI, or publication. Use nix-prefetch-git from the
same Nixpkgs revision as the factory. A prospective plan is not provenance
of an imported image.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

REV = re.compile(r'[0-9a-f]{40}')
HASH = re.compile(r'[0-9abcdfghijklmnpqrsvwxyz]{52}')
REPO = re.compile(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+')
DONOR = '8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78'
REVIEW = '31606972555846a3d5ba15fc4abcc1d01cb09ef7'
TORCH = 'd70fd61bab718a3d49b053efa8058efc0566b2b0'
TRITON = '675c59878aa2280b31f722aaf42b825fcee21de8'
TLLVM = '4611156032e1ebac68b2b8f6107b1475a7c60800'
EIGEN = '1d8b82b0740839c0de7f1242a3585e3390ff5f33'
KEYS = {
    'systems': ('ROCM_SYSTEMS_REF', 'ROCm/rocm-systems', False, False),
    'libraries': ('ROCM_LIBRARIES_REF', 'ROCm/rocm-libraries', False, False),
    'migraphx': ('MIGRAPHX_REF', 'ROCm/AMDMIGraphX', False, False),
    'pytorch': ('PYTORCH_REF', 'ROCm/pytorch', True, True),
    'torchvision': ('TORCHVISION_REF', 'pytorch/vision', True, False),
    'torchaudio': ('TORCHAUDIO_REF', 'ROCm/audio', True, False),
    'ort': ('ORT_VERSION', 'microsoft/onnxruntime', True, False),
    'triton': ('TRITON_REF', 'triton-lang/triton', True, False),
}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def spec(repo, rev, submodules=False, keep_git=False):
    need(bool(REPO.fullmatch(repo) and REV.fullmatch(rev)), 'invalid immutable source')
    return dict(url='https://github.com/' + repo + '.git', rev=rev,
                fetchSubmodules=submodules, leaveDotGit=keep_git)


def inventory(plan, sdk, cget=None):
    need(plan['source_repo'] == 'Schaka/rocm-gfx803' and plan['source_revision'] == DONOR, 'wrong donor')
    need(set(plan['sources']) == {x[0] for x in KEYS.values()}, 'source inventory incomplete')
    rows = {'schaka': spec('Schaka/rocm-gfx803', DONOR), 'review': spec('Schaka/rocm-gfx803', REVIEW)}
    for name, (key, repo, sub, git) in KEYS.items():
        pin = plan['sources'][key]
        need(pin['repo'] == repo, 'source owner changed: ' + key)
        rows[name] = spec(repo, pin['rev'], sub, git)
    need(rows['pytorch']['rev'] == TORCH and rows['triton']['rev'] == TRITON, 'reviewed torch/triton pair changed')
    rows['tritonLLVM'] = spec('triton-lang/llvm-project', TLLVM)
    for name in ('llvm', 'spirv', 'rocmCmake', 'systems') + tuple(k for k in ('hipify', 'libhipcxx') if k in sdk['sources']):
        pin = sdk['sources'][name]
        rows['sdk.' + name] = spec(pin['repo'], pin['rev'])
    rows['ortEigen'] = dict(url='https://gitlab.com/libeigen/eigen.git', rev=EIGEN, fetchSubmodules=False, leaveDotGit=False)
    if cget is not None:
        need(cget['schema'] == 'gfx803.cget-source-candidate.v1', 'invalid cget source inventory')
        for name, pin in cget['git_sources'].items():
            rows['cget.' + name] = spec(pin['repo'], pin['rev'], pin.get('fetchSubmodules', False))
    return rows


def command(row):
    args = ['nix-prefetch-git', '--url', row['url'], '--rev', row['rev']]
    if row['fetchSubmodules']:
        args.append('--fetch-submodules')
    if row['leaveDotGit']:
        args.append('--leave-dotGit')
    return args


def result(row, raw):
    need(raw.get('rev') == row['rev'] and raw.get('url') == row['url'], 'prefetch returned wrong revision or URL')
    for key in ('fetchSubmodules', 'leaveDotGit'):
        need(raw.get(key) is row[key], 'prefetch mode mismatch: ' + key)
    need(isinstance(raw.get('sha256'), str) and HASH.fullmatch(raw['sha256']), 'missing Nix recursive SHA256')
    return dict(row, sha256=raw['sha256'])


def checked_existing(rows, previous):
    need(previous.get('schema') == 'gfx803.native-source-hashes.v1', 'invalid checkpoint schema')
    old = previous.get('inventory')
    need(isinstance(old, dict) and all(k in rows and rows[k] == v for k, v in old.items()),
         'checkpoint belongs to another source plan')
    completed = previous['completed']
    need(set(completed) <= set(old), 'unexpected checkpoint key')
    return {k: result(rows[k], v) for k, v in completed.items()}


def projection(rows, completed):
    need(set(rows) == set(completed), 'incomplete acquisition')
    return dict(sourceHashes={k: completed[k]['sha256'] for k in rows if not k.startswith(('sdk.', 'cget.')) and k not in ('tritonLLVM', 'ortEigen')},
                sdkSourceHashes={k[4:]: completed[k]['sha256'] for k in rows if k.startswith('sdk.')},
                cgetSourceHashes={k[5:]: completed[k]['sha256'] for k in rows if k.startswith('cget.')},
                ortEigen=dict(eigenRev=EIGEN, eigenHash=completed['ortEigen']['sha256']),
                tritonLLVM=dict(repo='triton-lang/llvm-project', rev=TLLVM, hash=completed['tritonLLVM']['sha256']))


def atomic_write(path, doc):
    tmp = path.with_name(path.name + '.tmp')
    with tmp.open('x') as f:
        json.dump(doc, f, sort_keys=True, indent=2)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-plan', type=Path, required=True)
    p.add_argument('--sdk-plan', type=Path, required=True)
    p.add_argument('--cget-plan', type=Path)
    p.add_argument('--checkpoint', type=Path, required=True)
    p.add_argument('--timeout', type=int, default=90)
    p.add_argument('--only', action='append', default=[])
    a = p.parse_args()
    rows = inventory(json.loads(a.source_plan.read_text()), json.loads(a.sdk_plan.read_text()),
                     json.loads(a.cget_plan.read_text()) if a.cget_plan else None)
    need(a.timeout > 0 and set(a.only) <= set(rows), 'invalid acquisition scope')
    done = checked_existing(rows, json.loads(a.checkpoint.read_text())) if a.checkpoint.exists() else {}
    def save():
        doc = dict(schema='gfx803.native-source-hashes.v1', inventory=rows, completed=done,
                   complete=set(rows) == set(done), release_admitted=False)
        if doc['complete']:
            doc['factoryInputs'] = projection(rows, done)
        atomic_write(a.checkpoint, doc)
    for k, row in rows.items():
        if k in done or (a.only and k not in a.only):
            continue
        identical = next((v for v in done.values() if all(v.get(key) == value for key, value in row.items())), None)
        raw = identical if identical is not None else json.loads(subprocess.check_output(command(row), timeout=a.timeout, text=True))
        done[k] = result(row, raw)
        save()
        print('acquired', k, flush=True)
    save()


if __name__ == '__main__':
    main()
