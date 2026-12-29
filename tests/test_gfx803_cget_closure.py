import tempfile
import unittest
from pathlib import Path
from scripts.gfx803_cget_closure import OWNERS, CACHE_GROUPS, audit_cache, filtered, receipt


class CgetClosure(unittest.TestCase):
    def test_exact_and_refusals(self):
        raw = b'# upstream\npackage@1 -DTEST=Off\nROCm/rocMLIR@old\n'
        inv = dict(entries=['package@1 -DTEST=Off'], revision='a'*40, git_blob='b'*40)
        for component, keys in OWNERS.items():
            with self.subTest(component=component), tempfile.TemporaryDirectory() as td:
                owners = {k: str(Path(td)/k) for k in keys}
                for p in owners.values(): Path(p).mkdir()
                doc = receipt(component, raw, inv, owners)
                self.assertEqual(list(doc['owners']), list(keys))
                self.assertFalse(doc['release_admitted'])
                with self.assertRaises(ValueError): receipt(component, raw.replace(b'@1', b'@2'), inv, owners)
                missing = dict(owners); missing.pop(keys[0])
                with self.assertRaises(ValueError): receipt(component, raw, inv, missing)
                alias = dict(owners); alias[keys[0]] = alias[keys[1]]
                with self.assertRaises(ValueError): receipt(component, raw, inv, alias)
                with self.assertRaises(FileNotFoundError): receipt(component, raw, inv, dict(owners, **{keys[0]: td+'/absent'}))
    def test_actual_cache_owner_binding(self):
        for component, keys in OWNERS.items():
            with self.subTest(component=component), tempfile.TemporaryDirectory() as td:
                owners = {k: str(Path(td)/k) for k in keys}
                for p in owners.values(): Path(p).mkdir()
                lines = [f'{names[0]}:PATH={owners[owner]}' for owner, names in CACHE_GROUPS[component]]
                self.assertEqual(len(audit_cache(component, '\n'.join(lines), owners)), len(lines))
                with self.assertRaises(ValueError): audit_cache(component, '\n'.join(lines[1:]), owners)
                other = Path(td)/'wrong'; other.mkdir()
                bad = [lines[0].split('=')[0]+'='+str(other)] + lines[1:]
                with self.assertRaises(ValueError): audit_cache(component, '\n'.join(bad), owners)
                with self.assertRaises(ValueError): audit_cache(component, '\n'.join(lines+[lines[0]]), owners)
    def test_filter_matches_original_exclusions(self):
        self.assertEqual(filtered(b'# x\n\n../composablekernel/ #composable_kernel\nROCm/rocmlirTriton@a\nzlib@1\n'), ['zlib@1'])

if __name__ == '__main__': unittest.main()
