import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_incident_join import correlate_repro_journal

class JournalCorrelation(unittest.TestCase):
    def test_scoped_order(self):
        rows=[dict(boot_id="a-b",monotonic_ns=2000,stage="submitted",operation=0)]
        journal=[dict(_BOOT_ID="ab",__MONOTONIC_TIMESTAMP="3",MESSAGE="ring gfx timeout"),
                 dict(_BOOT_ID="other",__MONOTONIC_TIMESTAMP="4",MESSAGE="BACO reset"),
                 dict(_BOOT_ID="ab",__MONOTONIC_TIMESTAMP="6",MESSAGE="BACO reset")]
        r=correlate_repro_journal(rows,journal,dict(boot_id="a-b",worker_start_ns=1000,worker_end_ns=5000))
        self.assertEqual([x["phase"] for x in r["events"]],["worker_window_or_interrupted","post_worker"])
        self.assertEqual(r["events"][0]["prior_stage"],"submitted")
        self.assertEqual(r["root_cause"],"unresolved")
    def test_no_fabricated_time(self):
        r=correlate_repro_journal([], [dict(_BOOT_ID="ab",MESSAGE="BACO reset")],dict(boot_id="ab",worker_start_ns=0))
        self.assertEqual(r["events"],[])
        self.assertEqual(r["excluded_rows"],1)
    def test_unscoped(self):
        self.assertEqual(correlate_repro_journal([],[],{})["status"],"unscoped")
