import sys
import tempfile
import unittest
from pathlib import Path
import subprocess
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from gfx803_radv_incident_resolve import resolve, digest, build_id, executable_loads


class ResolveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        root = Path(cls.tmp.name)
        c = root/'fixture.c'
        c.write_text('int fixture(int x) { return x + 1; }\n')
        cls.elf, cls.debug = root/'fixture.so', root/'fixture.debug'
        subprocess.run(['cc', '-g', '-shared', '-fPIC', '-Wl,--build-id', str(c), '-o', str(cls.elf)], check=True)
        subprocess.run(['objcopy', '--only-keep-debug', cls.elf, cls.debug], check=True)
        subprocess.run(['objcopy', '--strip-debug', cls.elf], check=True)
        cls.sha, cls.bid = digest(cls.elf), build_id(cls.elf)
        raw = subprocess.check_output(['nm','-D',cls.elf], text=True)
        cls.va = int(next(l.split()[0] for l in raw.splitlines() if l.endswith(' T fixture')),16)
        cls.base = 0x10000000
        off, va, size = next(r for r in executable_loads(cls.elf) if r[1] <= cls.va < r[1]+r[2])
        cls.mapping = (cls.base+va,cls.base+va+size,off)

    def run_resolve(self, **kw):
        args=dict(elf=self.elf, debug=self.debug, expected_sha=self.sha, expected_build=self.bid,
                  points={'fixture':self.va},base=self.base,mapping=self.mapping)
        args.update(kw)
        return resolve(**args)

    def test_real_split_debug(self):
        r=self.run_resolve()
        self.assertIn('fixture',r['points']['fixture']['symbol_lines'])
        self.assertTrue(any('fixture.c:1' in s for s in r['points']['fixture']['symbol_lines']))
        self.assertFalse(r['causal_repair_proven'])
    def test_wrong_hash(self):
        with self.assertRaises(ValueError): self.run_resolve(expected_sha='0'*64)
    def test_wrong_build(self):
        with self.assertRaises(ValueError): self.run_resolve(expected_build='0'*40)
    def test_wrong_mapping(self):
        a,b,c=self.mapping
        with self.assertRaises(ValueError): self.run_resolve(mapping=(a,b,c+1))
    def test_outside(self):
        with self.assertRaises(ValueError): self.run_resolve(points={'bad':0})
    def test_missing_debug_optional(self):
        self.assertIsNone(self.run_resolve(debug=None)['debug_sha256'])
    def test_stripped_as_debug(self):
        with self.assertRaises(ValueError): self.run_resolve(debug=self.elf)

if __name__=='__main__': unittest.main()
