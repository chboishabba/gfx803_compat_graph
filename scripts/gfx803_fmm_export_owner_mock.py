#!/usr/bin/env python3
"""Compile the exact export leaves before/after applying the excluded RFC."""
import argparse
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REL = Path('projects/rocr-runtime/libhsakmt/src/fmm.c')
PATCH = ROOT / 'patches/rocr/gfx803-fmm-export-owner-candidate.patch'
FIXTURE = ROOT / 'tests/fixtures/gfx803_fmm_export_owner.c'


def leaves(source):
    names = ('hsakmt_fmm_export_dma_buf_fd', 'hsakmt_fmm_share_memory')
    return '\n\n'.join(re.search(r'^HSAKMT_STATUS ' + name +
                                 r'\([^;]*?\n\{[\s\S]*?^\}',
                                 source, re.M)[0] for name in names) + '\n'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('composed_fmm', type=Path,
                   help='fmm.c after the existing FMM retirement candidate')
    a = p.parse_args()
    original = a.composed_fmm.read_text()
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        target = root / REL
        target.parent.mkdir(parents=True)
        target.write_text(original)
        (root/'old.c').write_text(leaves(original))
        for args in (['git','apply','--check',str(PATCH)],
                     ['git','apply',str(PATCH)]):
            subprocess.run(args, cwd=root, check=True, timeout=15)
        (root/'new.c').write_text(leaves(target.read_text()))
        shutil.copyfile(FIXTURE, root/'fixture.c')
        subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror',
                        '-pedantic','fixture.c','-o','fixture'], cwd=root,
                       check=True, timeout=30)
        subprocess.run(['./fixture'], cwd=root, check=True, timeout=10)


if __name__ == '__main__':
    main()
