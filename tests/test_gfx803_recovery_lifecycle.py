import sys
from pathlib import Path
import unittest
import subprocess
import tempfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from gfx803_recovery_lifecycle_audit import blob

class Lifecycle(unittest.TestCase):
    def test_blob(self):
        self.assertEqual(blob(b""),"e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")
    def test_c(self):
        with tempfile.TemporaryDirectory() as d:
            exe=Path(d)/"model"
            subprocess.run(["cc","-std=c11","-Wall","-Wextra","-Werror","-pedantic",
                str(ROOT/"scripts/gfx803_recovery_lifecycle_mock.c"),"-o",str(exe)],check=True,timeout=30)
            out=subprocess.check_output([str(exe)],text=True,timeout=10)
            self.assertIn("25 PASS",out)
