"""CPU-only checks of native linkage receipt identity; no actual kernel build."""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from gfx803_link_continuity import require_object_continuity


class LinkContinuityTests(unittest.TestCase):
    def test_complete_unchanged(self):
        before = {'linux-build/a.o': 'a', 'linux-build/b.o': 'b'}
        after = dict(before, **{'linux-build/vmlinux': 'v'})
        snapshot = before.copy(), after.copy()
        require_object_continuity(before, after)
        self.assertEqual((before, after), snapshot)

    def test_empty_inventory(self):
        with self.assertRaisesRegex(ValueError, 'missing pre-link'):
            require_object_continuity({}, {'linux-build/vmlinux': 'v'})

    def test_missing_object(self):
        with self.assertRaisesRegex(RuntimeError, 'a.o'):
            require_object_continuity({'a.o': 'a'}, {'vmlinux': 'v'})

    def test_changed_object(self):
        with self.assertRaisesRegex(RuntimeError, 'b.o'):
            require_object_continuity({'b.o': 'b'}, {'b.o': 'new', 'vmlinux': 'v'})

    def test_all_presence_and_identity_combinations(self):
        from itertools import product
        before = {'a.o': 'a', 'b.o': 'b', 'c.o': 'c'}
        for values in product(('missing', 'same', 'changed'), repeat=3):
            after = {'vmlinux': 'v'}
            for (key, digest), value in zip(before.items(), values):
                if value != 'missing':
                    after[key] = digest if value == 'same' else 'new'
            with self.subTest(values=values):
                if all(v == 'same' for v in values):
                    require_object_continuity(before, after)
                else:
                    with self.assertRaises(RuntimeError):
                        require_object_continuity(before, after)


if __name__ == '__main__':
    unittest.main()
