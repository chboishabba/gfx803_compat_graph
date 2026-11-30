import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_host_progress_join import analyse,delta

def row(n,boot="b",ticks=10):
    return dict(event="host_sample",seq=n,boot_id=boot,monotonic_ns=n*10,
        end_ns=n*10+1,dropped_before=0,raw={"stat":f"cpu0 {ticks} 0 0 10 0 0 0 0"},
        tasks=[])

class HostProgress(unittest.TestCase):
    def test_counter_delta(self):
        self.assertEqual(delta([1,2],[3,4]),[2,2])
    def test_counter_reset(self):
        self.assertIsNone(delta([4],[1]))
    def test_cross_boot(self):
        self.assertFalse(analyse([row(0),row(1,"c")])["intervals"][0]["continuous"])
    def test_gap(self):
        self.assertFalse(analyse([row(0),row(2)])["intervals"][0]["continuous"])
    def test_cpu_busy_not_causal(self):
        x=analyse([row(0),row(1,ticks=20)])
        self.assertEqual(x["intervals"][0]["cpu"]["cpu0"]["busy_ticks"],10)
        self.assertEqual(x["causal_attribution"],"unresolved")
    def test_missing_boot(self):
        self.assertFalse(analyse([row(0,""),row(1,"")])["intervals"][0]["continuous"])
    def test_no_gpu_claim(self):
        self.assertEqual(analyse([])["gpu_progress"],"unobserved")
