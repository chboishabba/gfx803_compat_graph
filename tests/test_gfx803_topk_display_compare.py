"""CPU-only paired timing disposition."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import gfx803_topk_display_compare as c

class Compare(unittest.TestCase):
    def test_partial_and_threshold(self):
        a = dict(device="d", boot_id="b", warmup=10, iterations=50, timeout=90,
                 lila_head="l", observer_head="o", observer_sha256="s", sources={},
                 runtime=dict(hsa={"sha256":"h"}, kernel="k", torch_hip={"sha256":"a"},
                              environment={}))
        b = dict(a, runtime=dict(a["runtime"], torch_hip={"sha256":"b"}))
        row = dict(torch="t", hip="h", arch="gfx803", median_ms="1")
        q = c.compare((a,{3:row}), (b,{3:dict(row, median_ms="1.2")}))
        self.assertEqual(q["paired_count"], 1)
        self.assertEqual(q["exceeds_10_percent"], [3])
        self.assertFalse(q["complete_schaka_benchmark"])
        self.assertEqual(q["cases"][4]["status"], "known-fault-withheld")
        self.assertEqual(q["cases"][5]["status"], "known-fault-withheld")
        self.assertIn(5, c.HISTORICAL_DISPLAY_CASES)
        with self.assertRaises(ValueError):
            c.compare((a,{3:row}), (a,{3:row}))
        with self.assertRaises(ValueError):
            c.compare((a,{3:row}), (dict(b, boot_id="other"),{3:row}))

if __name__ == "__main__":
    unittest.main()
