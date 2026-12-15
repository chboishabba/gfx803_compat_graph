#!/usr/bin/env python3
"""Bind selected offline dependency owners to the original filtered requirements.
A receipt records build inputs, not GPU acceptance or historical equivalence.
"""
import argparse
import hashlib
import json
from pathlib import Path

OWNERS = {
    'miopen': ('bzip2', 'sqlite', 'zstd', 'miopenJson', 'functionalPlus',
               'miopenEigen', 'frugallyDeep', 'googletest'),
    'migraphx': ('abseil', 'protobuf', 'migraphxJson', 'pybind11', 'msgpack',
                 'sqlite', 'migraphxRocmCmake', 'migraphxEigen', 'zlib'),
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def filtered(raw):
    return [line for line in raw.decode('utf-8').splitlines()
            if line.strip() and not line.lstrip().startswith('#')
            and 'composable_kernel' not in line.lower() and 'rocmlir' not in line.lower()]


def receipt(component, raw, inventory, owners):
    require(component in OWNERS, 'unknown consumer')
    require(filtered(raw) == inventory['entries'], 'original retained requirements changed')
    require(set(owners) == set(OWNERS[component]), 'missing or unexpected dependency owner')
    resolved = {}
    for name, path in owners.items():
        root = Path(path).resolve(strict=True)
        require(root.is_dir(), 'missing owner: ' + name)
        require(root not in resolved.values(), 'duplicate dependency output')
        resolved[name] = root
    return dict(schema='gfx803.cget-consumer-inputs.v1', component=component,
                revision=inventory['revision'], original_requirements_blob=inventory['git_blob'],
                filtered_requirements_sha256=hashlib.sha256(raw).hexdigest(),
                owners={k: str(resolved[k]) for k in OWNERS[component]},
                dependency_build_inputs_bound=True, gpu_executed=False, release_admitted=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--component', choices=OWNERS, required=True)
    p.add_argument('--requirements', type=Path, required=True)
    p.add_argument('--inventory', type=Path, required=True)
    p.add_argument('--owners', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    doc = receipt(a.component, a.requirements.read_bytes(),
                  json.loads(a.inventory.read_text()), json.loads(a.owners.read_text()))
    with a.out.open('x') as f:
        json.dump(doc, f, indent=2, sort_keys=True)
        f.write('\n')


if __name__ == '__main__':
    main()
