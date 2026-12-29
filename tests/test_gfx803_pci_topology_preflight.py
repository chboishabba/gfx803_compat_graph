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

    def add_iommu(self, cap=(1<<55)|(1<<54), ecap=2):
        unit = self.root / 'devices/virtual/iommu/dmar0'
        (unit / 'devices').mkdir(parents=True)
        (unit / 'intel-iommu').mkdir()
        (unit / 'devices' / self.bdf).symlink_to(self.dev)
        (self.dev / 'iommu').symlink_to(unit)
        (unit / 'intel-iommu/cap').write_text(f'{cap:x}\n')
        (unit / 'intel-iommu/ecap').write_text(f'{ecap:x}\n')
        return unit
    def test_host_capability_no_power_requirement(self):
        self.add_iommu()
        (self.dev/'d3cold_allowed').unlink()
        r=self.report()
        self.assertTrue(r['host_capability_candidate_only'])
        self.assertFalse(r['candidate_topology_only'])
        self.assertFalse(r['host_dma_isolated'])
        self.assertFalse(r['physical_retirement_certified'])
    def test_missing_unit_refuses_host_capability(self):
        self.assertFalse(self.report()['host_capability_candidate_only'])
    def test_reverse_link_missing(self):
        unit=self.add_iommu()
        (unit/'devices'/self.bdf).unlink()
        self.assertFalse(self.report()['host_capability_candidate_only'])
    def test_each_capability_is_required(self):
        unit=self.add_iommu()
        for cap,ecap in ((1<<55,2),(1<<54,2),((1<<55)|(1<<54),0)):
            (unit/'intel-iommu/cap').write_text(f'{cap:x}')
            (unit/'intel-iommu/ecap').write_text(f'{ecap:x}')
            self.assertFalse(self.report()['host_capability_candidate_only'])
    def test_malformed_and_all_ones_are_unknown(self):
        unit=self.add_iommu()
        for bad in ('ffffffffffffffff','not-hex','10000000000000000'):
            (unit/'intel-iommu/cap').write_text(bad)
            r=self.report()
            self.assertIsNone(r['functions'][self.bdf]['intel_iommu']['read_drain'])
            self.assertFalse(r['host_capability_candidate_only'])
    def test_capabilities_are_not_enablement(self):
        self.add_iommu(ecap=2|4|(1<<29)|(1<<40)|(1<<43))
        r=self.report(); c=r['functions'][self.bdf]['intel_iommu']
        for k in ('device_iotlb_support','page_request_support','pasid_support','scalable_mode_support'):
            self.assertTrue(c[k])
        self.assertFalse(r['host_dma_isolated'])
    def test_same_group_companion_refuses_host(self):
        self.add_iommu()
        self.add('0000:01:00.1')
        self.assertFalse(self.report()['host_capability_candidate_only'])
    def test_separate_group_companion_does_not_decide_host(self):
        self.add_iommu()
        other=self.add('0000:01:00.1')
        group=self.root/'kernel/iommu_groups/8'; (group/'devices').mkdir(parents=True)
        (group/'type').write_text('DMA\n')
        (self.group/'devices/0000:01:00.1').unlink()
        (other/'iommu_group').unlink(); (other/'iommu_group').symlink_to(group)
        (group/'devices/0000:01:00.1').symlink_to(other)
        r=self.report()
        self.assertTrue(r['host_capability_candidate_only'])
        self.assertFalse(r['candidate_topology_only'])
        self.assertFalse(r['host_dma_isolated'])
    def test_lazy_domain_refuses_host_even_with_caps(self):
        self.add_iommu(); (self.group/'type').write_text('DMA-FQ\n')
        self.assertFalse(self.report()['host_capability_candidate_only'])

    def add_firmware(self, dev, name, groups):
        node = self.root / "devices/acpi" / name
        node.mkdir(parents=True)
        (dev / "firmware_node").symlink_to(node)
        for state, resources in groups.items():
            directory = node / ("power_resources_" + state)
            directory.mkdir()
            for resource in resources:
                target = self.root / "devices/acpi/resources" / resource
                target.mkdir(parents=True, exist_ok=True)
                (directory / resource).symlink_to(target)
        return node

    def test_power_resource_join_companion_and_bridge(self):
        companion = self.add('0000:01:00.1')
        bridge = self.dev.parent
        (self.bus / bridge.name).symlink_to(bridge)
        self.add_firmware(self.dev, 'gpu', {'D0':['rail'], 'D3hot':['aux']})
        self.add_firmware(companion, 'audio', {'D0':['rail'], 'wakeup':['aux']})
        self.add_firmware(bridge, 'bridge', {'D0':['rail']})
        r = self.report(); p = r['platform_power']
        rail = str(self.root / 'devices/acpi/resources/rail')
        self.assertEqual(p['resource_users'][rail],
                         [[bridge.name,'D0'],[self.bdf,'D0'],['0000:01:00.1','D0']])
        self.assertIsNone(p['nodes'][self.bdf]['resource_sets']['wakeup'])
        self.assertFalse(p['complete_power_coverage'])
        self.assertFalse(p['wake_exclusion_proven'])
        self.assertFalse(r['local_power_isolated'])

    def test_missing_power_group_is_unknown(self):
        self.add_firmware(self.dev, 'gpu', {})
        p = self.report()['platform_power']
        self.assertTrue(all(x is None for x in p['nodes'][self.bdf]['resource_sets'].values()))
        self.assertFalse(p['complete_power_coverage'])

    def test_broken_resource_link_is_unknown_not_partial(self):
        n = self.add_firmware(self.dev, 'gpu', {'D0':['rail']})
        (n/'power_resources_D0/broken').symlink_to(self.root/'missing')
        self.assertIsNone(self.report()['platform_power']['nodes'][self.bdf]['resource_sets']['D0'])

    def test_board_identity_is_passive_metadata(self):
        dmi = self.root/'class/dmi/id'; dmi.mkdir(parents=True)
        (dmi/'board_name').write_text('Z270M MORTAR (MS-7A69)\n')
        p = self.report()['platform_power']
        self.assertEqual(p['dmi']['board_name'], 'Z270M MORTAR (MS-7A69)')
        self.assertIsNone(p['dmi']['bios_version'])
        self.assertFalse(p['wake_exclusion_proven'])

    def test_external_firmware_link_is_unknown(self):
        with tempfile.TemporaryDirectory() as outside:
            (self.dev/'firmware_node').symlink_to(outside)
            self.assertIsNone(self.report()['platform_power']['nodes'][self.bdf])

if __name__=='__main__': unittest.main()
