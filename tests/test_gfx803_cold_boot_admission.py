"""CPU-only fresh boot admission predicate tests; no device access."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_cold_boot_admission import assess

class ColdBoot(unittest.TestCase):
    def setUp(self):
        self.device="0000:01:00.0"
        self.boot="boot-new"
        self.faults=[dict(device=self.device,boot_id="boot-old")]
        self.rows=[dict(_BOOT_ID=self.boot,MESSAGE="Linux version test",__CURSOR="c0"),
            dict(_BOOT_ID=self.boot,MESSAGE="amdgpu "+self.device+" initialized",__CURSOR="c1")]
    def test_candidate(self):
        self.assertEqual(assess(self.device,self.boot,self.faults,self.rows),"c1")
    def test_same_boot_and_foreign(self):
        for f in (dict(device=self.device,boot_id=self.boot),
                  dict(device="other",boot_id="boot-old")):
            with self.assertRaises(ValueError):assess(self.device,self.boot,[*self.faults,f],self.rows)
    def test_reset_and_timeout(self):
        for message in ("amdgpu GPU reset succeeded","kfd failed to evict process queues",
                        "QCM fence wait loop timeout expired","GPU HANG","TC4 page fault"):
            with self.assertRaises(ValueError):
                assess(self.device,self.boot,self.faults,[*self.rows,dict(_BOOT_ID=self.boot,MESSAGE=message,__CURSOR="c2")])
    def test_missing_boot_initialization_cursor_and_foreign_row(self):
        for rows in (self.rows[1:],self.rows[:1],
                     [self.rows[0],dict(self.rows[1],__CURSOR=None)],
                     [self.rows[0],dict(self.rows[1],_BOOT_ID="other")]):
            with self.assertRaises(ValueError):assess(self.device,self.boot,self.faults,rows)
    def test_empty_inventory(self):
        with self.assertRaises(ValueError):assess(self.device,self.boot,[],self.rows)
if __name__=="__main__":unittest.main()
