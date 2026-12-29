import tempfile,unittest
from pathlib import Path
from scripts.gfx803_bounded_devcoredump import capture
class Capture(unittest.TestCase):
    def test_payload(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);d=p/"data";d.write_bytes(b"original dump")
            o=p/"out";o.mkdir()
            q=capture(d,o,1,3)
            self.assertTrue(q["copy_complete"])
            self.assertEqual((o/"amdgpu-devcoredump.bin").read_bytes(),d.read_bytes())
    def test_cap(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);d=p/"data";d.write_bytes(b"x"*(2**20+1))
            o=p/"out";o.mkdir()
            self.assertFalse(capture(d,o,1,3)["copy_complete"])
