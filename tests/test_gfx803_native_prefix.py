import json
from pathlib import Path
import tempfile
import unittest
from scripts.gfx803_native_prefix import compose

class PrefixTests(unittest.TestCase):
    def test_selected_family_replaces_all_stock_aliases(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); base=p/'base'; native=p/'native'; out=p/'out'
            for d in (base,native): (d/'lib').mkdir(parents=True)
            (base/'lib/librocblas.so.1').write_bytes(b'stock')
            (base/'lib/librocblas.so').symlink_to('librocblas.so.1')
            (base/'lib/librocblas.so.0').write_bytes(b'stock-other')
            (base/'lib/libkeep.so').write_bytes(b'keep')
            (native/'lib/librocblas.so.2').write_bytes(b'new')
            (native/'lib/librocblas.so').symlink_to('librocblas.so.2')
            compose(base,{'rocblas':native},out)
            self.assertEqual((out/'lib/librocblas.so').read_bytes(),b'new')
            self.assertFalse((out/'lib/librocblas.so.0').exists())
            self.assertFalse((out/'lib/librocblas.so.1').exists())
            self.assertEqual((out/'lib/libkeep.so').read_bytes(),b'keep')
            self.assertFalse(json.loads((out/'share/gfx803/prefix.json').read_text())['release_admitted'])
    def test_migraphx_python_module_and_extra_family(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); base=p/'base'; native=p/'native'; out=p/'out'
            for d in (base,native): (d/'lib/python3.12/site-packages').mkdir(parents=True)
            module='lib/python3.12/site-packages/migraphx.cpython-312-x86_64-linux-gnu.so'
            (base/module).write_bytes(b'stock')
            (base/'lib/libmigraphx.so').write_bytes(b'stock')
            (base/'lib/libmigraphx_old.so.1').write_bytes(b'stock')
            (native/module).write_bytes(b'new')
            (native/'lib/libmigraphx.so').write_bytes(b'new')
            compose(base,{'migraphx':native},out)
            self.assertEqual((out/module).resolve(),native/module)
            self.assertFalse((out/'lib/libmigraphx_old.so.1').exists())
            self.assertEqual(json.loads((out/'share/gfx803/prefix.json').read_text())['selected_libraries'][module]['owner'],'migraphx')
    def test_refuse_wrong_owner(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); base=p/'base'; a=p/'a'; b=p/'b'
            for d in (base,a,b): (d/'lib').mkdir(parents=True)
            (a/'lib/librocblas.so').write_bytes(b'a'); (b/'lib/librocblas.so').write_bytes(b'b'); (b/'lib/libMIOpen.so').write_bytes(b'b')
            with self.assertRaises(ValueError): compose(base,{'rocblas':a,'miopen':b},p/'out')
    def test_refuse_external_native_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); base=p/'base'; a=p/'a'
            for d in (base,a): (d/'lib').mkdir(parents=True)
            (base/'lib/librocblas.so').write_bytes(b'stock'); (a/'lib/librocblas.so').symlink_to(base/'lib/librocblas.so')
            with self.assertRaises(ValueError): compose(base,{'rocblas':a},p/'out')
    def test_refuse_missing_primary_and_nonempty_output(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); base=p/'base'; a=p/'a'; out=p/'out'
            for d in (base,a,out): d.mkdir()
            with self.assertRaises(ValueError): compose(base,{'rocblas':a},out)
            (out/'sentinel').write_text('keep')
            with self.assertRaises(ValueError): compose(base,{},out)
    def test_metadata_copied_for_relative_prefix(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); base=p/'base'; (base/'lib/cmake').mkdir(parents=True)
            (base/'lib/cmake/config.cmake').write_text('relative')
            compose(base,{},p/'out')
            self.assertFalse((p/'out/lib/cmake/config.cmake').is_symlink())
    def test_directory_cycle_refused(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td); base=p/'base'; (base/'lib').mkdir(parents=True); (base/'lib/cycle').symlink_to(base/'lib',target_is_directory=True)
            with self.assertRaises(ValueError): compose(base,{},p/'out')
if __name__=='__main__': unittest.main()
