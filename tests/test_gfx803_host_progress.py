import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_host_progress_join import analyse,delta,psi,irq,relation,discriminate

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
    def test_psi(self):
        self.assertEqual(psi("some avg10=0.00 total=123"),{"some":[123]})
    def test_irq_cpu_identity(self):
        a=irq(" CPU0 CPU2\n 7: 10 20 PCI amdgpu")
        b=irq(" CPU2 CPU0\n 7: 25 12 PCI amdgpu")
        self.assertEqual(a[("7:PCI amdgpu","CPU0")],[10])
        self.assertEqual(b[("7:PCI amdgpu","CPU0")],[12])
    def test_irq_label_change(self):
        self.assertFalse(irq(" CPU0\n 7: 10 PCI old").keys() & irq(" CPU0\n 7: 12 PCI new").keys())
    def event(self,kind,lo=10,hi=20,**kw):
        e=dict(kind=kind,boot_id="b",device="gpu",dependency="f",
               clock="monotonic_ns",lo=lo,hi=hi)
        e.update(kw)
        return e
    def test_clock_overlap(self):
        self.assertEqual(relation(self.event("a"),self.event("b",20,30)),"overlap")
    def test_cross_clock(self):
        self.assertEqual(relation(self.event("a"),self.event("b",clock="wall")),"unobserved")
    def test_cross_boot_events(self):
        self.assertEqual(relation(self.event("a"),self.event("b",boot_id="other")),"unobserved")
    def test_strict_order(self):
        self.assertEqual(relation(self.event("a"),self.event("b",21,30)),"before")
    def test_worker_starvation_requires_dependency(self):
        a=self.event("runnable_delayed")
        b=self.event("device_needs_worker",dependency="other")
        self.assertEqual(discriminate([a,b])["findings"],[])
        b["dependency"]="f"
        self.assertEqual(discriminate([a,b])["findings"][0]["hypothesis"],"worker_starvation")
    def test_lock_wait(self):
        x=discriminate([self.event("lock_wait"),self.event("dependency_blocked")])
        self.assertEqual(x["findings"][0]["status"],"candidate_supported")
    def test_completion_delay(self):
        x=discriminate([self.event("device_writeback"),self.event("host_completion_delayed")])
        self.assertEqual(x["findings"][0]["hypothesis"],"completion_delay")
    def test_device_nonprogress_requires_host_service(self):
        a=self.event("device_nonprogress")
        self.assertEqual(discriminate([a])["findings"],[])
        self.assertEqual(discriminate([a,self.event("host_service_verified")])["findings"][0]["hypothesis"],"device_nonprogress")
    def test_heartbeat_gap_not_lockup(self):
        self.assertEqual(discriminate([self.event("collector_gap")])["findings"],[])
    def test_nonoverlap_ambiguous(self):
        x=discriminate([self.event("lock_wait"),self.event("dependency_blocked",30,40)])
        self.assertEqual(x["findings"][0]["status"],"ambiguous")
