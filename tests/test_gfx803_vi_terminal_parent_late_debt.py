"""Compile the actual added parent disposition leaf; synthetic CPU controls only."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / 'patches/linux/gfx803-vi-terminal-parent-late-debt-candidate.patch'

class TerminalParentLateDebt(unittest.TestCase):
    def test_original_parent_disposition(self):
        added = '\n'.join(x[1:] for x in PATCH.read_text().splitlines()
                          if x.startswith('+') and not x.startswith('+++'))
        match = re.search(r'^static int amdgpu_terminal_parent_backing_fini\(.*?^\}', added, re.M | re.S)
        self.assertIsNotNone(match)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p/'leaf.inc').write_text(match.group(0)+'\n')
            subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-I',td,
                            str(ROOT/'tests/fixtures/gfx803_vi_terminal_parent_late_debt.c'),
                            '-o',str(p/'check')],check=True,timeout=30)
            self.assertIn('216 parent disposition controls passed',
                          subprocess.check_output([str(p/'check')],text=True,timeout=30))

if __name__ == '__main__': unittest.main()
