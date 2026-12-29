import tempfile
import unittest
from pathlib import Path
from scripts.gfx803_native_loader import check_ldd, check_maps

class LoaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.store=Path(self.tmp.name); self.a=self.store/'a'; self.b=self.store/'b'; self.a.mkdir(); self.b.mkdir()
        self.good=self.a/'libamd_smi.so.27'; self.good.touch()
        self.bad=self.b/'payload.so'; self.bad.touch()
        self.link=self.b/'libamd_smi.so'; self.link.symlink_to(self.bad)
        self.owners={'smi':self.a}; self.families={'libamd_smi':'smi'}
    def ldd(self,s): return check_ldd(s,self.owners,self.families,self.store)
    def maps(self,s,req=()): return check_maps(s,self.owners,self.families,req,self.store)
    def line(self,p): return f'1-2 r-xp 000000 00:00 1 {p}'
    def test_exact(self):
        self.assertEqual(self.ldd(f'libamd_smi.so.27 => {self.good} (0x123)'),[str(self.good)])
        self.assertEqual(self.maps(self.line(self.good),['libamd_smi']),[str(self.good)])
    def test_alias_escape(self):
        with self.assertRaises(ValueError): self.ldd(f'libamd_smi.so => {self.bad} (0x123)')
        with self.assertRaises(ValueError): self.maps(self.line(self.link))
    def test_missing_or_malformed(self):
        with self.assertRaises(ValueError): self.ldd('libamd_smi.so => not found')
        with self.assertRaises(ValueError): self.ldd('unexpected output')
        with self.assertRaises(ValueError): self.maps('', ['libamd_smi'])
    def test_deleted(self):
        with self.assertRaises(ValueError): self.maps(self.line(str(self.good)+' (deleted)'))
if __name__=='__main__': unittest.main()
