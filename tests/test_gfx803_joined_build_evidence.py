import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from gfx803_native_qualification_build import digest, patched_c_objects, kernel_artifacts

class JoinedBuildEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ls, self.kb = self.root/'linux-source', self.root/'linux-build'
        self.ls.mkdir(); self.kb.mkdir()
        self.staged = {'output_sha256': {}}
        for rel in ('a/iommu.c', 'b/iommu.c', 'b/header.h'):
            p = self.ls/rel; p.parent.mkdir(exist_ok=True); p.write_text(rel)
            self.staged['output_sha256'][rel] = digest(p)
        self.objects = patched_c_objects(self.staged)
        for rel in self.objects:
            p = self.kb/rel; p.parent.mkdir(exist_ok=True); p.write_text(rel)
        (self.kb/'.config').write_text('fixture')
        self.config = digest(self.kb/'.config')
    def evidence(self, linked=False, modular=False):
        return kernel_artifacts(self.root,self.staged,self.objects,self.config,linked=linked,modular=modular)
    def test_all_changed_objects(self):
        self.assertEqual(self.objects,['a/iommu.o','b/iommu.o'])
        self.assertEqual(len(self.evidence()),2)
    def test_no_link_without_binary(self):
        with self.assertRaises(RuntimeError): self.evidence(linked=True)
    def test_modular_requires_module(self):
        (self.kb/'vmlinux').write_text('kernel')
        with self.assertRaises(RuntimeError): self.evidence(linked=True,modular=True)
    def test_linked_built_in(self):
        (self.kb/'vmlinux').write_text('kernel')
        self.assertEqual(len(self.evidence(linked=True)),3)
    def test_linked_modular(self):
        (self.kb/'vmlinux').write_text('kernel')
        p=self.kb/'drivers/gpu/drm/amd/amdgpu/amdgpu.ko'; p.parent.mkdir(parents=True); p.write_text('module')
        self.assertEqual(len(self.evidence(linked=True,modular=True)),4)
    def test_missing_object(self):
        (self.kb/self.objects[0]).unlink()
        with self.assertRaises(RuntimeError): self.evidence()
    def test_empty_object(self):
        (self.kb/self.objects[0]).write_bytes(b'')
        with self.assertRaises(RuntimeError): self.evidence()
    def test_changed_source(self):
        (self.ls/'b/header.h').write_text('changed')
        with self.assertRaises(RuntimeError): self.evidence()
    def test_changed_config(self):
        (self.kb/'.config').write_text('changed')
        with self.assertRaises(RuntimeError): self.evidence()
    def test_subset_refused(self):
        self.objects=self.objects[:1]
        with self.assertRaises(ValueError): self.evidence()
    def test_unsafe_path(self):
        self.staged['output_sha256']['../x.c']='bad'
        with self.assertRaises(ValueError): patched_c_objects(self.staged)
    def test_empty_inventory(self):
        with self.assertRaises(ValueError): patched_c_objects({'output_sha256':{}})

if __name__=='__main__': unittest.main()
