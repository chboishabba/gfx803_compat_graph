"""CPU stubs for the original backing release leaf, never a native kernel test."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

class BackingOwner(unittest.TestCase):
    def test_actual_release_leaf(self):
        patch = (ROOT / 'patches/linux/gfx803-vtd-iqe-backing-owner-candidate.patch').read_text()
        section = re.split(r'^@@ .*@@.*$',patch,flags=re.M)[1]
        post = '\n'.join(l[1:] for l in section.splitlines() if l.startswith((' ', '+')))
        leaf = post[post.index('static bool qi_has'):post.index('\nstatic void free_iommu')]+'\n'
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d/'leaf.inc').write_text(leaf)
            subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-I',td,
                str(ROOT/'tests/fixtures/gfx803_vtd_iqe_backing_owner.c'),'-o',str(d/'test')],
                check=True,timeout=30)
            self.assertIn('null, two retained owners, repeated release, clean release PASS',
                          subprocess.check_output([str(d/'test')],text=True,timeout=30))
