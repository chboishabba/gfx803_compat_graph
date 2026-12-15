"""Validate actual mapped/linked ROCm families against selected immutable owners."""
from pathlib import Path
import re


def require(ok, why):
    if not ok:
        raise ValueError(why)


def family_match(name, stem):
    return (name == stem + '.so' or name.startswith(stem + '.so.')
            or (stem == 'libmigraphx' and name.startswith(stem + '_') and '.so' in name))


def check_path(path, alias, owners, families, store=Path('/nix/store')):
    real = path.resolve(strict=True)
    require(real.is_relative_to(store), 'non-store loader path: ' + str(real))
    for stem, owner in families.items():
        if any(family_match(name, stem) for name in (alias, path.name, real.name)):
            require(real.is_relative_to(owners[owner]), f'wrong {stem} owner: {alias} -> {real}')
    return real


def check_ldd(raw, owners, families, store=Path('/nix/store')):
    result = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith('linux-vdso.so'):
            continue
        require('not found' not in line, 'unresolved loader: ' + line)
        match = re.fullmatch(r'(?:(\S+)\s+=>\s+)?(/\S+)\s+\(0x[0-9a-fA-F]+\)', line)
        require(match is not None, 'unrecognized loader line: ' + line)
        path = Path(match[2])
        result.append(str(check_path(path, match[1] or path.name, owners, families, store)))
    return result


def check_maps(raw, owners, families, required=(), store=Path('/nix/store')):
    seen = set()
    paths = set()
    for line in raw.splitlines():
        fields = line.split(None, 5)
        if len(fields) != 6 or not fields[5].startswith('/'):
            continue
        path = Path(fields[5].removesuffix(' (deleted)'))
        if not any(family_match(path.name, stem) for stem in families):
            continue
        require(not fields[5].endswith(' (deleted)'), 'deleted native mapping: ' + fields[5])
        real = check_path(path, path.name, owners, families, store)
        paths.add(str(real))
        seen.update(stem for stem in families if family_match(path.name, stem) or family_match(real.name, stem))
    require(set(required) <= seen, 'required native mappings absent: ' + str(sorted(set(required)-seen)))
    return sorted(paths)
