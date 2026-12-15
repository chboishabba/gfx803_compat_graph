#!/usr/bin/env python3
"""Conservative read-only checkpoint inventory. Never grants deletion authority."""
import argparse
import json
import os
import re
from collections import defaultdict
from pathlib import Path

SUFFIXES = {'.pt', '.pth', '.safetensors', '.ckpt', '.bin', '.npz', '.npy'}
STEP = re.compile(r'(?:dense_)?step_(\d+)\.pt$')
HEX = re.compile(r'[0-9a-f]{64}$')


def scan(roots, max_json_bytes=32*1024*1024):
    files = {}; jsons = []; errors = []; links = []
    for root in roots:
        for folder, dirs, names in os.walk(root, followlinks=False, onerror=lambda e: errors.append(str(e))):
            dirs[:] = sorted(d for d in dirs if d != '.git')
            base = Path(folder)
            for name in sorted(names):
                p = base/name
                try:
                    if p.is_symlink():
                        links.append(str(p)); continue
                    if p.suffix.lower() in SUFFIXES and p.is_file():
                        st = p.stat(); files[str(p)] = dict(bytes=st.st_size, device=st.st_dev, inode=st.st_ino)
                    elif p.suffix.lower() == '.json' and p.is_file():
                        jsons.append(p)
                except OSError as e: errors.append(str(e))
    refs = defaultdict(set); hashes = defaultdict(set); receipts = defaultdict(set); registrations = {}
    for p in sorted(set(jsons)):
        try:
            if p.stat().st_size > max_json_bytes: raise ValueError('JSON size limit')
            q = json.loads(p.read_bytes())
            if p.name == 'registration.json': registrations[str(p.parent)] = q
            if isinstance(q, dict) and isinstance(q.get('checkpoint_sha256'), str) and p.name.startswith('receipt_'):
                m = re.fullmatch(r'receipt_(\d+)\.json',p.name)
                if m:
                    for prefix in ('step_', 'dense_step_'):
                        receipts[str(p.parent/(prefix+m[1]+'.pt'))].add(q['checkpoint_sha256'])
            stack = [q]
            while stack:
                x = stack.pop()
                if isinstance(x, dict): stack.extend(x.values())
                elif isinstance(x,list): stack.extend(x)
                elif isinstance(x,str):
                    if HEX.fullmatch(x): hashes[x].add(str(p))
                    elif Path(x).suffix.lower() in SUFFIXES and '\n' not in x and len(x)<4096:
                        path = Path(x)
                        try: refs[str((p.parent/path).resolve())].add(str(p))
                        except (OSError, RuntimeError, ValueError) as e: errors.append(f'{p}: {e}')
        except (OSError,ValueError,TypeError,RecursionError) as e: errors.append(f'{p}: {e}')
    by_inode = defaultdict(list); by_size = defaultdict(list); rows=[]
    for name, info in sorted(files.items()):
        p=Path(name); why=[]; match=STEP.fullmatch(p.name); reg=registrations.get(str(p.parent))
        if refs[name]: why.append('explicit_path_reference')
        digest_refs=set().union(*(hashes[h] for h in receipts[name])) if receipts[name] else set()
        if digest_refs: why.append('receipt_digest_reference')
        if p.name=='source-reference.npz': why.append('numerical_witness')
        if match and isinstance(reg,dict):
            policy=reg.get('spec',{}).get('checkpoint_retention') if isinstance(reg.get('spec'),dict) else None
            if not isinstance(policy,dict) or policy.get('kind')!='milestone_latest_v1': why.append('historical_full_retention_chain')
            else:
                step=int(match[1]); anchors=policy.get('anchors',[])
                if not isinstance(anchors,list) or step in anchors: why.append('registered_anchor_or_unknown_policy')
                actual=[int(m[1]) for x in files if Path(x).parent==p.parent and (m:=STEP.fullmatch(Path(x).name))]
                if actual and step==max(actual): why.append('latest_payload')
                if not (p.parent/f'retired_{step:06d}.json').is_file(): why.append('no_retirement_marker')
        else: why.append('unclassified_payload_or_witness')
        # A marker and a recorded digest alone do not prove byte identity or no external consumers.
        rows.append(dict(path=name,**info,classification='keep_or_review',reasons=why,
                         path_references=sorted(refs[name]),receipt_digest_claims=sorted(receipts[name]),
                         digest_references=sorted(digest_refs)))
        by_inode[(info['device'],info['inode'])].append(name);by_size[info['bytes']].append(name)
    return dict(schema='gfx803.checkpoint-inventory.v1',roots=[str(r) for r in roots],
        payload_count=len(rows),logical_bytes=sum(x['bytes'] for x in rows),
        unique_inode_bytes=sum(files[v[0]]['bytes'] for v in by_inode.values()),
        existing_hardlinks=[v for v in by_inode.values() if len(v)>1],
        same_size_review_groups=[dict(bytes=k,paths=v) for k,v in sorted(by_size.items(),reverse=True) if len(v)>1],
        skipped_symlinks=links,errors=errors,registered_runs=len(registrations),payloads=rows,
        scope='JSON path/digest claims within supplied roots only; no checkpoint content hashing; same size is not equivalence; external paths and non-JSON references may be missing',
        deletion_authorized=False,filesystem_modified=False,gpu_executed=False)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('roots',nargs='+',type=Path)
    a=p.parse_args(); roots=[r.resolve(strict=True) for r in a.roots]
    if not all(r.is_dir() for r in roots):p.error('directory roots required')
    print(json.dumps(scan(roots),indent=2))


if __name__=='__main__':main()
