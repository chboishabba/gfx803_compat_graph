"""Exercise original checked TTM clear leaf with CPU stubs; no kernel/GPU claim."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / 'patches/linux/gfx803-ttm-original-backing-release-screen-candidate.patch'

class BackingReleaseScreen(unittest.TestCase):
    def test_actual_clear_leaf(self):
        lines = PATCH.read_text().splitlines()
        added = '\n'.join(x[1:] for x in lines if x.startswith('+') and not x.startswith('+++'))
        leaf = added[added.index('static int ttm_device_clear_lru_dma_mappings('):
                     added.index('\nstatic int ttm_device_clear_dma_mappings_internal(')].rstrip()+'\n'
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td)
            (directory/'leaf.inc').write_text(leaf)
            subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                            '-I', td, str(ROOT/'tests/fixtures/gfx803_ttm_backing_release_screen.c'),
                            '-o', str(directory/'check')], check=True, timeout=30)
            self.assertIn('9 checked clear controls passed',
                          subprocess.check_output([str(directory/'check')], text=True, timeout=30))

if __name__ == '__main__':
    unittest.main()
