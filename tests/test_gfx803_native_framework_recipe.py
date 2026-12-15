import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile
from scripts.gfx803_native_framework_recipe import RECIPES, blob, relocate, wheel

class FrameworkTests(unittest.TestCase):
    def archive(self, root, name='torch', version='2.14.0+gitd70fd61', tag='cp312-cp312-linux_x86_64', elf=b'\x7fELFfake'):
        p = root / 'candidate.whl'
        with zipfile.ZipFile(p, 'w') as z:
            z.writestr('x.dist-info/METADATA', f'Name: {name}\nVersion: {version}\n')
            z.writestr('x.dist-info/WHEEL', f'Tag: {tag}\n')
            z.writestr('torch/lib/libtorch_hip.so', elf)
        return p

    def test_torch_identity(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td); self.archive(p)
            self.assertEqual(len(wheel('pytorch', p)['hip_member_sha256']), 64)

    def test_reject_wrong_wheel(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            for bad in ({'name':'numpy'}, {'version':'2.0'}, {'tag':'py3-none-any'}, {'tag':'cp313-cp313-linux_x86_64'}, {'elf':b'bad'}):
                with self.subTest(bad=bad):
                    self.archive(p, **bad)
                    with self.assertRaises(ValueError): wheel('pytorch', p)

    def test_vllm_abi3(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td); self.archive(p, name='vllm', version='0.29.0+gfx803', tag='cp38-abi3-manylinux_2_28_x86_64')
            self.assertEqual(wheel('vllm', p)['version'], '0.29.0+gfx803')

    @unittest.skipUnless(os.environ.get('GFX803_FRAMEWORK_DONOR'), 'original donor not supplied')
    def test_exact_donor_shell_syntax(self):
        for component, (stem, expected) in RECIPES.items():
            with self.subTest(component=component):
                data = (Path(os.environ['GFX803_FRAMEWORK_DONOR']) / 'scripts/build' / (stem + '.sh')).read_bytes()
                self.assertEqual(blob(data), expected)
                subprocess.run(['bash', '-n'], input=relocate(component, data.decode()), text=True, check=True)

if __name__ == '__main__': unittest.main()
