#!/usr/bin/env python3
"""Bind ORT's original archive declarations to local, verified bytes.
Do not use FETCHCONTENT_SOURCE_DIR to skip upstream PATCH_COMMAND steps.
Eigen is the existing Schaka exception, supplied by the exact git checkout.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit


def require(ok, why):
    if not ok:
        raise ValueError(why)


def blob(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def mirror_path(root, url):
    parts = urlsplit(url)
    require(parts.scheme == 'https' and parts.netloc and not parts.query and not parts.fragment,
            'unexpected dependency URL')
    path = PurePosixPath(parts.netloc + parts.path)
    require(not path.is_absolute() and '..' not in path.parts, 'unsafe mirror path')
    return root / path


def bind(raw, inventory, root, selected):
    require(blob(raw) == inventory['git_blob'], 'original ORT dependency manifest changed')
    entries = {x['name']: x for x in inventory['entries']}
    require(len(entries) == len(inventory['entries']), 'duplicate dependency names')
    require(set(selected) <= set(entries) and 'eigen' not in selected, 'invalid mirror selection')
    seen = set()
    out = []
    for line in raw.decode().splitlines(keepends=True):
        if not line.strip() or line.startswith('#'):
            out.append(line)
            continue
        name, url, sha1 = line.rstrip('\r\n').split(';')
        require(name not in seen and entries.get(name) == dict(name=name,url=url,sha1=sha1), 'original declaration mismatch')
        seen.add(name)
        local = mirror_path(root, url)
        if name in selected:
            require(local.is_file(), 'missing selected archive: ' + name)
            with local.open('rb') as f:
                require(hashlib.file_digest(f, 'sha1').hexdigest() == sha1, 'archive hash mismatch: ' + name)
        else:
            require(not local.exists(), 'unselected archive unexpectedly present: ' + name)
        # The unselected URL is local but deliberately missing. If the actual
        # build activates that owner it fails closed, never falls back online.
        out.append(f'{name};{local};{sha1}\n')
    require(seen == set(entries), 'missing original declaration')
    return ''.join(out)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--deps', type=Path, required=True)
    p.add_argument('--inventory', type=Path, required=True)
    p.add_argument('--mirror', type=Path, required=True)
    a = p.parse_args()
    selected = json.loads((a.mirror/'selected.json').read_text())
    new = bind(a.deps.read_bytes(), json.loads(a.inventory.read_text()), a.mirror, selected)
    a.deps.write_text(new)


if __name__ == '__main__':
    main()
