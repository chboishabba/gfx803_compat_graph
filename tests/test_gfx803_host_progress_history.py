import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_host_progress_history import journal_events,heartbeat_events,align_wall
from gfx803_host_progress_join import relation

class History(unittest.TestCase):
    def test_journal_receive_not_occurrence(self):
        e=journal_events([dict(_BOOT_ID="boot",__MONOTONIC_TIMESTAMP="123",MESSAGE="ring gfx timeout")])[0]
        self.assertEqual(e["lo"],123000)
        self.assertEqual(e["occurrence_time"],"unknown")
        self.assertEqual(relation(e,dict(e,clock="monotonic_ns")),"unobserved")
    def test_missing_boot(self):
        self.assertEqual(journal_events([dict(__MONOTONIC_TIMESTAMP="123",MESSAGE="ring gfx timeout")]),[])
    def test_heartbeat_boot(self):
        rows=[dict(event="host_alive",monotonic_ns=42)]
        self.assertEqual(heartbeat_events(rows,None),[])
        self.assertEqual(heartbeat_events(rows,"boot")[0]["lo"],42)
    def test_cross_boot_heartbeat(self):
        self.assertEqual(heartbeat_events([dict(event="host_alive",monotonic_ns=42,boot_id="old")],"new"),[])
    def anchor(self,w,m,boot="b"):
        return dict(boot_id=boot,realtime_ns=w,realtime_anchor_lo_ns=m,realtime_anchor_hi_ns=m+10)
    def test_alignment_conditional(self):
        e=align_wall(15000000,15000000,self.anchor(10000000,10000000),self.anchor(20000000,20000000))
        self.assertEqual(e["clock"],"conditional_monotonic_ns")
        self.assertLessEqual(e["lo"],15000000)
        self.assertGreaterEqual(e["hi"],15000000)
    def test_clock_step(self):
        self.assertIsNone(align_wall(15000000,15000000,self.anchor(10000000,10000000),self.anchor(20000000,25000000)))
    def test_cross_boot_alignment(self):
        self.assertIsNone(align_wall(15,15,self.anchor(10,10),self.anchor(20,20,"c")))
    def test_extrapolation(self):
        self.assertIsNone(align_wall(9,9,self.anchor(10,10),self.anchor(20,20)))
