#!/usr/bin/env python3
"""Build only the ordered ROCr qualification profile; never install or run GPU code."""
import argparse
from pathlib import Path
import shutil

from gfx803_native_rfc_stage import stage, digest, verify_staged_tree
from gfx803_native_qualification_build import checkpoint, run_phase


def artifacts(root, build):
    archive = build / 'libhsakmt/archive/libhsakmt.a'
    libraries = sorted((build / 'rocr/lib').glob('libhsa-runtime64.so.*'))
    if not libraries:
        raise RuntimeError('missing versioned ROCr shared library')
    result = {}
    for path, magic in [(archive, b'!<arch>\n'), *[(p, b'\x7fELF') for p in libraries]]:
        resolved = path.resolve(strict=True)
        if build not in resolved.parents or not resolved.is_file():
            raise RuntimeError('invalid artifact: ' + str(path))
        with resolved.open('rb') as stream:
            if stream.read(len(magic)) != magic:
                raise RuntimeError('invalid artifact format: ' + str(path))
        result[str(path.relative_to(root))] = digest(resolved)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--rocr-source', required=True, type=Path)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--jobs', type=int, default=2)
    p.add_argument('--phase-timeout', type=int, default=3600)
    p.add_argument('--rocr-cmake-arg', action='append', default=[])
    a = p.parse_args()
    source = a.rocr_source.resolve(strict=True)
    root = a.out.resolve()
    if a.jobs < 1 or a.phase_timeout < 1:
        p.error('positive jobs and timeout required')
    if root.exists() or root == source or source in root.parents:
        p.error('fresh output outside source required')
    if not (source / 'projects/rocr-runtime/CMakeLists.txt').is_file():
        p.error('complete prerequisite-applied ROCr donor required')
    if not shutil.which('cmake'):
        p.error('cmake missing from PATH')
    root.mkdir(parents=True)
    state = dict(schema=1, profile='rocr-qualification-only', phases=[],
                 scope='ROCr linked artifacts only; no kernel build or GPU execution',
                 build_pass=False, rocr_build_pass=False, kernel_linked=False,
                 kunit_executed=False, deployment_authorized=False, gpu_executed=False,
                 physical_retirement_certified=False, same_boot_admitted=False,
                 deployed_source_equivalence=False)
    checkpoint(root, state)
    try:
        rs, rb = root / 'rocr-source', root / 'rocr-build'
        state['rocr_stage'] = stage('rocr', source, rs, full_tree=True, qualification=True)
        checkpoint(root, state)
        run_phase(root, state, 'rocr-config',
                  ['cmake', '-S', rs / 'projects/rocr-runtime', '-B', rb,
                   '-DBUILD_ROCR=ON', '-DBUILD_SHARED_LIBS=ON',
                   '-DEXPORT_TO_USER_PACKAGE_REGISTRY=OFF', *a.rocr_cmake_arg], a.phase_timeout)
        cache = rb / 'CMakeCache.txt'
        state['cmake_cache_sha256'] = digest(cache)
        checkpoint(root, state)
        run_phase(root, state, 'rocr-build',
                  ['cmake', '--build', rb, '--parallel', a.jobs,
                   '--target', 'hsakmt', 'hsa-runtime64'], a.phase_timeout)
        if digest(cache) != state['cmake_cache_sha256']:
            raise RuntimeError('CMake cache changed during build')
        for rel, sha in state['rocr_stage']['output_sha256'].items():
            if digest(rs / rel) != sha:
                raise RuntimeError('ROCr staged postimage changed: ' + rel)
        state['rocr_full_tree_verified'] = verify_staged_tree(rs, state['rocr_stage'])
        state['artifacts'] = artifacts(root, rb)
        state['rocr_build_pass'] = True
        state['build_pass'] = True
    except BaseException as exc:
        state['error'] = type(exc).__name__ + ': ' + str(exc)
        raise
    finally:
        checkpoint(root, state)


if __name__ == '__main__':
    main()
