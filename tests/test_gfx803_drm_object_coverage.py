"""Offline acceptance of the isolated native build inventory contract."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from gfx803_drm_qualification_build import validate_object_coverage


class DrmObjectCoverage(unittest.TestCase):
    def test_complete(self):
        staged = {"output_sha256": {
            "drivers/foo/a.c": "one", "drivers/foo/b.c": "two",
            "include/foo.h": "three"}}
        self.assertEqual(validate_object_coverage(staged, (
            "drivers/foo/a.o", "drivers/foo/b.o", "drivers/foo/extra.o")),
            ["drivers/foo/a.o", "drivers/foo/b.o"])

    def test_missing(self):
        with self.assertRaisesRegex(ValueError, "drivers/foo/b.o"):
            validate_object_coverage({"output_sha256": {
                "drivers/foo/a.c": "one", "drivers/foo/b.c": "two"}},
                ("drivers/foo/a.o",))

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate_object_coverage({"output_sha256": {"a.c": "one"}},
                                     ("a.o", "a.o"))

    def test_empty(self):
        for inventory in ({}, {"include/foo.h": "one"}):
            with self.assertRaises(ValueError):
                validate_object_coverage({"output_sha256": inventory}, ("a.o",))


if __name__ == "__main__":
    unittest.main()
