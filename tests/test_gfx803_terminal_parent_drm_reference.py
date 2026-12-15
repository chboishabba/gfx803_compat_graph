"""Compile the exact added managed-reference transfer leaves against CPU stubs."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / 'patches/linux/gfx803-terminal-parent-drm-reference-candidate.patch'

class TerminalParentReference(unittest.TestCase):
    def test_original_managed_ref(self):
        added = '\n'.join(x[1:] for x in PATCH.read_text().splitlines()
                          if x.startswith('+') and not x.startswith('+++'))
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            for filename, pattern in [
                ('helper.inc', r'^int drm_dev_take_managed_ref\(.*?^\}'),
                ('leaf.inc', r'^static int amdgpu_terminal_retain_drm_ref\(.*?^\}')]:
                match = re.search(pattern, added, re.M | re.S)
                self.assertIsNotNone(match)
                (p / filename).write_text(match.group(0) + '\n')
            subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                            '-I', td, str(ROOT/'tests/fixtures/gfx803_terminal_parent_drm_reference.c'),
                            '-o', str(p/'check')], check=True, timeout=30)
            self.assertIn('4 transfer dispositions plus idempotence passed',
                          subprocess.check_output([str(p/'check')], text=True, timeout=30))

if __name__ == '__main__':
    unittest.main()
