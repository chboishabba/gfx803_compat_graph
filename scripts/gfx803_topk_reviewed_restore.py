#!/usr/bin/env python3
"""Independently restore the exact published reviewed wheel, CPU-only.

No cache configuration, push, GPU operation, live symlink switch, rebuild or
release promotion. The receipt proves local root absence and restored bytes;
independence from the publishing workstation is an external observation.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess

import gfx803_topk_display_qualification as q
import gfx803_topk_reviewed_build as b
from gfx803_topk_reviewed_delivery import verify_overlay

CACHE = 'https://gfx803-rocm.cachix.org'
ROOTS = [str(q.REVIEWED_OVERLAY), q.REVIEWED_WHEEL]


def read(path):
    return json.loads(path.read_text())


def store_call(store, *args, check=True):
    return subprocess.run(['nix', '--store', store, *args], text=True,
                          capture_output=True, check=check, timeout=90)


def identity(store):
    ping = json.loads(store_call(store, 'store', 'ping', '--json').stdout)
    stat = Path('/nix/store').stat()
    return dict(store=store, ping=ping, store_device=stat.st_dev, store_inode=stat.st_ino,
                cache=CACHE, roots=ROOTS, wheel_sha256=q.REVIEWED_WHEEL_SHA,
                hip_sha256=q.REVIEWED_HIP_SHA, build_sha256=q.REVIEWED_BUILD_SHA)


def initial(store):
    current = identity(store)
    checks = []
    for root in ROOTS:
        visible = os.path.lexists(root)
        result = store_call(store, 'path-info', '--offline', root, check=False)
        b.require(not visible and result.returncode != 0,
                  'published root already available; not a fresh restore: '+root)
        checks.append(dict(path=root, filesystem_present=visible,
                           offline_path_info_rc=result.returncode,
                           stderr=result.stderr, stdout=result.stdout))
    return dict(schema='gfx803.reviewed-restore-initial.v1', identity=current,
                checks=checks, independent_client_certified=False)


def verify_restored(store, preflight):
    wheel = Path(q.REVIEWED_WHEEL)
    root = q.REVIEWED_OVERLAY
    embedded = root/'share/gfx803/reviewed-build-receipt.json'
    b.require(b.sha(embedded) == q.REVIEWED_BUILD_SHA, 'embedded receipt changed')
    receipt = read(embedded)
    b.require(receipt['review_head'] == q.REVIEW_HEAD and receipt['wheel_store'] == str(wheel)
              and receipt['wheel_sha256'] == q.REVIEWED_WHEEL_SHA
              and receipt['hip_member_sha256'] == q.REVIEWED_HIP_SHA,
              'wrong reviewed build identity')
    wheel_info = b.wheel_info(wheel)
    b.require(wheel_info['sha256'] == q.REVIEWED_WHEEL_SHA and
              wheel_info['hip_member_sha256'] == q.REVIEWED_HIP_SHA,
              'wrong restored wheel bytes')
    verify_overlay(root, receipt)
    closure = sorted(set(store_call(store, 'path-info', '--offline', '-r', str(root)).stdout.splitlines()))
    b.require(set(ROOTS + [receipt['rocm_store'], receipt['venv_store']]) <= set(closure),
              'restored closure missing original owners')
    env = dict(os.environ)
    for key in ('LD_PRELOAD','LD_AUDIT','LD_LIBRARY_PATH','PYTHONPATH','PYTHONHOME'):
        env.pop(key, None)
    env.update(CUDA_VISIBLE_DEVICES='', HIP_VISIBLE_DEVICES='', ROCR_VISIBLE_DEVICES='',
               PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1')
    code = ("import json,torch; print(json.dumps(dict(torch=torch.__version__,"
            "hip=torch.version.hip,file=torch.__file__,cuda_initialized=torch.cuda.is_initialized())))")
    raw = subprocess.check_output([str(root/'bin/gfx803-schaka101-python'), '-c', code],
                                  env=env, text=True, timeout=90)
    cpu = json.loads(raw.strip().splitlines()[-1])
    b.require(cpu['torch']=='2.14.0+gitd70fd61' and cpu['hip']=='7.16.26385'
              and cpu['cuda_initialized'] is False
              and Path(cpu['file']).resolve().is_relative_to(root/'torch-site'),
              'restored CPU import identity changed')
    return dict(schema='gfx803.reviewed-restore-candidate.v1', initial=preflight,
                wheel=wheel_info, embedded_receipt_sha256=b.sha(embedded), closure=closure,
                cpu_import=cpu, fresh_root_restore_verified=True,
                independent_client_certified=False, clean_client_restore_verified=False,
                live_links_modified=False, gpu_executed=False, release_admitted=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--store', choices=('daemon','local'), default='daemon')
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--resume', action='store_true')
    a = p.parse_args()
    if a.resume:
        preflight = read(a.output/'initial.json')
        b.require(preflight['schema']=='gfx803.reviewed-restore-initial.v1'
                  and preflight['identity']==identity(a.store)
                  and [row['path'] for row in preflight['checks']]==ROOTS
                  and all(row['filesystem_present'] is False and row['offline_path_info_rc'] != 0
                          for row in preflight['checks']),
                  'resume preflight identity changed')
        b.require(not (a.output/'restored.json').exists(), 'already restored; do not repeat')
    else:
        a.output.mkdir(parents=True, exist_ok=False)
        preflight = initial(a.store)
        b.write_new(a.output/'initial.json',preflight)
    # Nix copies only missing store objects; keep the original preflight and
    # attempt logs across bounded invocations. No trust bypass or GC.
    count = len(list(a.output.glob('copy-*.log')))
    with (a.output/f'copy-{count:04d}.log').open('xb') as f:
        subprocess.run(['nix','copy','--from',CACHE,'--to',a.store,*ROOTS],
                       stdout=f, stderr=subprocess.STDOUT, check=True, timeout=90)
    receipt = verify_restored(a.store,preflight)
    b.write_new(a.output/'restored.json',receipt)
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':
    main()
