import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_memory_history_audit import audit

class MemoryHistory(unittest.TestCase):
    def test_retained(self):
        p=Path(__file__).resolve().parents[1]/"docs/receipts/gfx803_topk_pr8_review_safe_20261114/kernel-previous-boot.log"
        x=audit(p.read_text().splitlines())
        self.assertEqual(x["records"],1307)
        self.assertEqual(x["ring_timeout_records"]["gfx"],127)
        self.assertEqual(sum(v for k,v in x["ring_timeout_records"].items() if k.startswith("comp")),19)
        self.assertEqual(x["counts"]["edc"],2)
        self.assertEqual(x["counts"]["full_reset"],2)
        self.assertEqual(x["counts"]["soft_reset"],88)
        self.assertEqual(x["counts"]["sdma"],0)
        self.assertEqual([(f["vmid"],f["pasid"]) for f in x["faults"]],[(7,7),(7,15)])
        self.assertTrue(all(f["decoded"] is not None for f in x["faults"]))
    def test_missing_not_excluded(self):
        self.assertTrue(audit([])["absent_patterns_are_not_exclusions"])
    def test_unscoped_status(self):
        x=audit(["Nov 14 12:39:32 kernel: VM_CONTEXT1_PROTECTION_FAULT_STATUS 0x0E0C4001",
                 "Nov 14 12:39:32 kernel: VM fault (0x01, vmid 7, pasid 7) at page 1, read from 'TC3' (0x54433300)"])
        self.assertIsNone(x["faults"][0]["decoded"])
