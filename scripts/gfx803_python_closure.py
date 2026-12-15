#!/usr/bin/env python3
"""Verify Schaka's selected Python closure without resolving or installing packages."""
import argparse
import hashlib
import importlib.metadata as md
import json
from pathlib import Path
from collections import deque
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

COMMON_BLOB = 'a1f8dbea3c2bb155957a130ad9b0db5737939ac4'
ROCM_BLOB = 'd2bf9898a8bdb11dca11594003087a38be571d76'
ROOTS = ('torch', 'torchvision', 'torchaudio', 'onnxruntime-migraphx', 'triton', 'vllm', 'numpy')


def require(ok, why):
    if not ok:
        raise ValueError(why)


def blob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def parse(raw, allow_common=False):
    result = []
    for line in raw.decode().splitlines():
        line = line.split('#', 1)[0].strip()
        if not line:
            continue
        if allow_common and line == '-r common.txt':
            continue
        require(not line.startswith('-'), 'unsupported requirement directive: '+line)
        req = Requirement(line)
        require(req.url is None, 'unbound direct URL: '+line)
        result.append(req)
    return result


def inventory(distributions):
    rows = {}
    for dist in distributions:
        name = canonicalize_name(dist.metadata['Name'])
        raw = dist.read_text('METADATA') or dist.read_text('PKG-INFO')
        require(raw is not None, 'missing distribution metadata: '+name)
        row = dict(version=dist.version, root=str(Path(dist.locate_file('')).resolve()),
                   metadata_sha256=hashlib.sha256(raw.encode()).hexdigest(),
                   requirements=list(dist.requires or []))
        require(name not in rows or rows[name] == row, 'ambiguous installed distribution: '+name)
        rows[name] = row
    return rows


def active(req, extra=''):
    return req.marker is None or req.marker.evaluate({'extra': extra})


def audit(rows, common, rocm, roots=ROOTS):
    # Only exact requirement declarations in the original rocm-only source may
    # be skipped, and only when emitted by vLLM itself. Common roots and all
    # dependencies reached from other consumers are always checked.
    common_set = {str(x) for x in common}
    exclusions = {str(x) for x in rocm} - common_set
    todo = deque((Requirement(name), 'root') for name in roots)
    todo.extend((req, 'vllm-common') for req in common if active(req))
    visited, omitted = set(), set()
    while todo:
        req, parent = todo.popleft()
        name = canonicalize_name(req.name)
        require(req.url is None, 'unbound direct dependency: '+str(req))
        if parent == 'vllm' and str(req) in exclusions:
            omitted.add(str(req))
            continue
        require(name in rows, f'{parent}: missing {req}')
        row = rows[name]
        require(req.specifier.contains(row['version'], prereleases=True),
                f'{parent}: {req} != {row["version"]}')
        for extra in {''} | set(req.extras):
            state = (name, extra)
            if state in visited:
                continue
            visited.add(state)
            for child in map(Requirement, row['requirements']):
                if active(child, extra):
                    todo.append((child, name))
    names = sorted({name for name, _ in visited})
    return dict(schema='gfx803.python-selected-closure.v1',
                distributions={name:rows[name] for name in names},
                original_rocm_only_omissions=sorted(omitted),
                full_vllm_rocm_extras_qualified=False, release_admitted=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--common', type=Path)
    p.add_argument('--rocm', type=Path)
    p.add_argument('--snapshot', action='store_true')
    p.add_argument('--expect', type=Path)
    p.add_argument('--out', type=Path)
    a = p.parse_args()
    rows = inventory(md.distributions())
    if a.expect:
        require(json.loads(a.expect.read_text()) == rows, 'Python environment differs from exact snapshot')
    if a.snapshot:
        doc = rows
    else:
        require(a.common is not None and a.rocm is not None, 'original requirements required')
        common, rocm = a.common.read_bytes(), a.rocm.read_bytes()
        require(blob(common) == COMMON_BLOB and blob(rocm) == ROCM_BLOB, 'original vLLM requirements changed')
        doc = audit(rows, parse(common), parse(rocm, allow_common=True))
    if a.out:
        with a.out.open('x') as f:
            json.dump(doc,f,indent=2,sort_keys=True); f.write('\n')
    else:
        print(json.dumps(doc,indent=2,sort_keys=True))


if __name__ == '__main__':
    main()
