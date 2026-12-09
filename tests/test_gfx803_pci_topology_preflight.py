import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.gfx803_pci_topology_preflight import snapshot

class TopologyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.bus = self.root / 'bus/pci/devices'
        self.bus.mkdir(parents=True)
        self.group = self.root / 'kernel/iommu_groups/7'
        (self.group / 'devices').mkdir(parents=True)
        (self.group / 'type').write_text('DMA\n')
        self.bdf = '0000:01:00.0'
        self.dev = self.add(self.bdf)
    def add(self, bdf):
        d = self.root / 'devices/pci0000:00/0000:00:01.0' / bdf
        d.mkdir(parents=True)
        (self.bus / bdf).symlink_to(d)
        (d / 'iommu_group').symlink_to(self.group)
        (self.group / 'devices' / bdf).symlink_to(d)
        for key, val in {'vendor':'0x1002','device':'0x67df','class':'0x030000','power_state':'D0','d3cold_allowed':'1'}.items():
            (d / key).write_text(val+'\n')
        return d
    def report(self):
        return snapshot(self.root,self.bdf)
    def test_eligible_topology_never_authorizes(self):
        r=self.report()
        self.assertTrue(r['candidate_topology_only'])
        for k in ('host_dma_isolated','local_power_isolated','physical_retirement_certified','same_boot_admitted','gpu_executed','deployment_authorized'):
            self.assertIs(r[k],False)
    def test_companion(self):
        self.add('0000:01:00.1')
        self.assertFalse(self.report()['candidate_topology_only'])
    def test_dma_fq(self):
        (self.group/'type').write_text('DMA-FQ\n')
        self.assertFalse(self.report()['candidate_topology_only'])
    def test_cached_cold_not_authority(self):
        (self.dev/'power_state').write_text('D3cold\n')
        self.assertFalse(self.report()['local_power_isolated'])
    def test_missing_group(self):
        (self.dev/'iommu_group').unlink()
        self.assertFalse(self.report()['candidate_topology_only'])
    def test_policy_missing(self):
        (self.dev/'d3cold_allowed').unlink()
        self.assertFalse(self.report()['candidate_topology_only'])
    def test_invalid_bdf(self):
        with self.assertRaises(ValueError): snapshot(self.root,'../config')
    def test_changing_topology(self):
        first={'target':self.bdf,'functions':{},'blockers':[]}
        second={**first,'blockers':['changed']}
        with patch('scripts.gfx803_pci_topology_preflight.inventory',side_effect=[first,second]):
            r=self.report()
            self.assertFalse(r['repeated_snapshot_equal'])
            self.assertFalse(r['candidate_topology_only'])

if __name__=='__main__': unittest.main()
