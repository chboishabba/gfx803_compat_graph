"""CPU predicate test extracted from the excluded native PCI seal."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / 'patches/linux/gfx803-pci-terminal-requester-config-seal-candidate.patch'

class TerminalPCISeal(unittest.TestCase):
    def test_native_master_write_predicate(self):
        added = '\n'.join(line[1:] for line in PATCH.read_text().splitlines()
                          if line.startswith('+') and not line.startswith('+++'))
        match = re.search(r'^static bool pci_terminal_master_write_blocked\(.*?^\}', added, re.M | re.S)
        self.assertIsNotNone(match)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p/'leaf.inc').write_text(match.group(0)+'\n')
            subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-I',td,
                            str(ROOT/'tests/fixtures/gfx803_pci_terminal_requester_seal.c'),
                            '-o',str(p/'check')],check=True,timeout=30)
            self.assertIn('4194304 predicate controls plus two dword controls passed',
                          subprocess.check_output([str(p/'check')],text=True,timeout=30))

    def test_original_writer_and_publication_order(self):
        added = '\n'.join(line[1:] for line in PATCH.read_text().splitlines()
                          if line.startswith('+') and not line.startswith('+++'))
        self.assertLess(added.index('list_add_tail(&owner->link'),
                        added.index('pci_terminal_config_barrier();'))
        self.assertLess(added.index('pci_terminal_config_barrier();'),
                        added.index('pci_clear_master(pdev);'))
        self.assertEqual(added.count('if (pci_terminal_master_write_blocked'),2)
        self.assertIn('IS_ENABLED(CONFIG_PCI_LOCKLESS_CONFIG)',added)

if __name__ == '__main__': unittest.main()
