#!/usr/bin/env python3
"""Assemble a build-only ROCm prefix with explicit native library owners.

The base SDK remains imported. Do not permit stock copies of replaced library
families in the visible library tree. No activation or release authorization.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

FAMILIES = {
    'runtime': ('libhsa-runtime64', 'libhsakmt', 'libamdhip64', 'libhiprtc', 'libhiprtc-builtins'),
    'rocblas': ('librocblas',), 'miopen': ('libMIOpen',),
    'rocsolver': ('librocsolver',), 'migraphx': ('libmigraphx', 'libmigraphx_c', 'libmigraphx_gpu', 'libmigraphx_ref', 'libmigraphx_device'),
    'shim': ('libgfx803_sgemm_shim',),
    'rocrand': ('librocrand',), 'hiprand': ('libhiprand',),
    'rocprim': (), 'hipblasCommon': (), 'hipcub': (), 'rocthrust': (),
    'rocfft': ('librocfft',), 'hipfft': ('libhipfft',),
    'rocsparse': ('librocsparse',), 'hipsparse': ('libhipsparse',),
    'hipblas': ('libhipblas',), 'hipsolver': ('libhipsolver',),
    'rocmCore': ('librocm-core',), 'amdsmi': ('libamd_smi',),
    'rocmSmi': ('librocm_smi64',), 'rocminfo': (),
    'rocprofilerRegister': ('librocprofiler-register',), 'hipfile': ('libhipfile',),
    'hipblaslt': ('libhipblaslt',), 'rccl': ('librccl',), 'libhipcxx': (),
}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def family(name, names):
    return any(name == n + '.so' or name.startswith(n + '.so.') or name == n + '.a' for n in names)


def owned_family(name, owner):
    if family(name, FAMILIES[owner]):
        return True
    if owner == 'migraphx':
        return ((name.startswith('libmigraphx_') and ('.so' in name or name.endswith('.a')))
                or (name.startswith('migraphx.') and name.endswith('.so')))
    return False


def walk(root, ancestors=()):
    real = root.resolve(strict=True)
    require(real not in ancestors, 'directory symlink cycle: ' + str(root))
    for p in sorted(root.iterdir()):
        if p.is_dir():
            for rel, item in walk(p, ancestors + (real,)):
                yield Path(p.name) / rel, item
        else:
            require(p.is_file(), 'missing or nonregular input: ' + str(p))
            yield Path(p.name), p.resolve(strict=True)


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def compose(base, components, out):
    require(set(components) <= FAMILIES.keys(), 'unknown component')
    require(not out.exists() or not any(out.iterdir()), 'prefix output must be empty')
    owners = {k: v.resolve(strict=True) for k, v in components.items()}
    base = base.resolve(strict=True)
    require(len(set(owners.values())) == len(owners) and base not in owners.values(), 'component owners must be distinct')
    selected = {}
    # Exclude imported copies of every selected library family, not just .so aliases.
    for rel, p in walk(base):
        if rel.parts[0] not in ('bin', 'include', 'lib', 'lib64', 'libexec', 'llvm', 'share', 'amdgcn', '.info'):
            continue
        if rel.parts[:2] == ('share', 'gfx803') or any(owned_family(n, k) for k in owners for n in (rel.name, p.name)):
            continue
        selected[rel] = ('bootstrap', p)
    for owner, root in owners.items():
        for rel, p in walk(root):
            if rel.parts[0] not in ('bin', 'include', 'lib', 'lib64', 'libexec', 'llvm', 'share', 'amdgcn', '.info') or rel.parts[:2] == ('share', 'gfx803'):
                continue
            require(p.is_relative_to(root), 'native output escaped owner: ' + str(p))
            for other in owners.keys() - {owner}:
                require(not any(owned_family(n, other) for n in (rel.name, p.name)), 'component exports another selected library family: ' + str(rel))
            prev = selected.get(rel)
            require(prev is None or prev[0] == 'bootstrap' or sha(prev[1]) == sha(p), 'conflicting native files: ' + str(rel))
            selected[rel] = (owner, p)
    for owner, root in owners.items():
        header = {'rocprim': 'include/rocprim/rocprim.hpp',
                  'hipblasCommon': 'include/hipblas-common/hipblas-common.h',
                  'hipcub': 'include/hipcub/hipcub.hpp', 'rocthrust': 'include/thrust/host_vector.h',
                  'rocminfo': 'bin/rocminfo',
                  'libhipcxx': 'include/hipccl/hip/std/atomic'}.get(owner)
        alias = Path(header) if header else Path('lib') / (FAMILIES[owner][0] + '.so')
        require(alias in selected and selected[alias][0] == owner, 'missing selected library alias: ' + str(alias))
        if owner == 'libhipcxx':
            config = Path('lib/cmake/libhipcxx/libhipcxx-config.cmake')
            require(config in selected and selected[config][0] == owner, 'missing libhipcxx package config')
    out.mkdir(parents=True, exist_ok=True)
    for rel, (owner, p) in selected.items():
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        # CMake and pkg-config prefix-relative metadata must see the composed
        # prefix, not the original path of a symlinked metadata file.
        if p.suffix in ('.cmake', '.pc') or rel.name == 'CMakeLists.txt':
            shutil.copyfile(p, dest)
        else:
            dest.symlink_to(p)
    share = out / 'share/gfx803'
    share.mkdir(parents=True, exist_ok=True)
    receipt = {'schema': 'gfx803.native-prefix-candidate.v1', 'bootstrap': str(base),
               'component_owners': {k: str(v) for k, v in owners.items()},
               'selected_libraries': {str(rel): {'owner': owner, 'file': str(p)} for rel, (owner, p) in selected.items() if any(owned_family(n, k) for k in owners for n in (rel.name, p.name))},
               'source_native_sdk': False, 'gpu_executed': False, 'release_admitted': False}
    with (share / 'prefix.json').open('x') as f:
        json.dump(receipt, f, indent=2, sort_keys=True)
        f.write('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, type=Path)
    parser.add_argument('--components', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    compose(args.base, {k: Path(v) for k, v in json.loads(args.components.read_text()).items()}, args.out)


if __name__ == '__main__':
    main()
