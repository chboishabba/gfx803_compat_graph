import hashlib
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from scripts import gfx803_python_closure as a

class WheelArchives(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.rows = {}
        self.make('demo', '1.0')

    def make(self, name, version, payload=b'original', tag='py3-none-any'):
        raw = f'Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n\n'.encode()
        self.rows[name] = dict(version=version, metadata_sha256=hashlib.sha256(raw).hexdigest())
        path = self.root / f'{name}-{version}-{tag}.whl'
        with ZipFile(path, 'w') as w:
            w.writestr(f'{name}-{version}.dist-info/METADATA', raw)
            w.writestr(f'{name}/__init__.py', payload)
        return path

    def test_exact(self):
        lock = a.verify_archive_lock(self.root, self.rows)
        self.assertEqual(a.verify_archive_lock(self.root, self.rows, lock), lock)
        self.assertFalse(lock['installed_file_integrity_verified'])

    def test_changed_payload(self):
        lock = a.verify_archive_lock(self.root, self.rows)
        self.make('demo', '1.0', b'changed')
        with self.assertRaises(ValueError): a.verify_archive_lock(self.root, self.rows, lock)

    def test_missing(self):
        self.make('leaf', '2.0').unlink()
        with self.assertRaises(ValueError): a.archive_inventory(self.root, self.rows)

    def test_extra(self):
        self.make('leaf', '2.0')
        self.rows.pop('leaf')
        with self.assertRaises(ValueError): a.archive_inventory(self.root, self.rows)

    def test_incompatible(self):
        (self.root/'demo-1.0-py3-none-any.whl').unlink()
        self.make('demo', '1.0', tag='cp27-cp27m-win32')
        with self.assertRaises(ValueError): a.archive_inventory(self.root, self.rows)

    def test_metadata_mismatch(self):
        self.rows['demo']['metadata_sha256'] = '0'*64
        with self.assertRaises(ValueError): a.archive_inventory(self.root, self.rows)

    def test_symlink(self):
        (self.root/'alias.whl').symlink_to(self.root/'demo-1.0-py3-none-any.whl')
        with self.assertRaises(ValueError): a.archive_inventory(self.root, self.rows)

    def test_duplicate(self):
        src = self.root/'demo-1.0-py3-none-any.whl'
        (self.root/'demo-1.0-1-py3-none-any.whl').write_bytes(src.read_bytes())
        with self.assertRaises(ValueError): a.archive_inventory(self.root, self.rows)

if __name__ == '__main__': unittest.main()
