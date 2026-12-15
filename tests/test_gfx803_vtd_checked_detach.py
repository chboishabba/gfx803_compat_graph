"""Compile the actual checked native detach consumer leaf, with CPU stubs."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / 'patches/linux/gfx803-vtd-checked-detach-consumer-candidate.patch'
FIXTURE = ROOT / 'tests/fixtures/gfx803_vtd_checked_detach.c'


def postimage(text, path):
    section, = [s for s in text.split('diff --git ')[1:] if s.startswith(f'a/{path} b/{path}\n')]
    lines = section.splitlines()
    start, = [i for i, l in enumerate(lines) if l.startswith('@@ ')]
    return '\n'.join(l[1:] for l in lines[start+1:] if l.startswith((' ', '+')))


class CheckedDetach(unittest.TestCase):
    def test_positive_consumer_and_refusals(self):
        text = PATCH.read_text()
        generic = postimage(text, 'drivers/iommu/iommu.c')
        self.assertNotIn('__iommu_attach_device(', generic)
        self.assertLess(generic.index('if (ret)'), generic.index('gdev->terminal_blocked = true;'))
        intel = postimage(text, 'drivers/iommu/intel/iommu.c')
        start = intel.rindex('\tret = intel_terminal_dma_ready(iommu, qi);')
        leaf = intel[start:intel.index('\n}', start)] + '\n'
        self.assertNotIn('qi_submit_sync(', leaf)
        self.assertNotIn('\tdomain_context_clear(', leaf)
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d/'leaf.inc').write_text(leaf)
            subprocess.run(['cc','-std=gnu11','-O2','-Wall','-Wextra','-Werror','-I',td,str(FIXTURE),'-o',str(d/'test')],check=True,timeout=30)
            result = subprocess.check_output([str(d/'test')],text=True,timeout=30)
            self.assertIn('1 positive native-consumer order; 9 refusal controls PASS',result)
            print(result,end='')


if __name__ == '__main__':
    unittest.main()
