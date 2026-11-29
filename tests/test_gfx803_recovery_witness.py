import sys
from pathlib import Path
from dataclasses import replace
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_recovery_witness import Recovery, Scope

class Witness(unittest.TestCase):
    def setUp(self):
        self.r=Recovery(Scope("boot","gpu",7,"vm","q","bo","back","pte","f","gfx","compute"),nodes=("a","b"))
        self.seq=0
    def send(self,kind,**kw):
        self.seq+=1
        e=dict(scope=self.r.scope,generation=self.r.state.generation,epoch=self.r.epoch,seq=self.seq,kind=kind,rc=0)
        e.update(kw)
        return self.r.apply(e)
    def start(self):
        self.assertTrue(self.send("hardware"))
        for n in self.r.nodes: self.assertTrue(self.send("start",node=n))
    def healthy(self):
        self.start()
        self.assertTrue(self.send("writer_release"))
        for n in self.r.nodes: self.assertTrue(self.send("map_queue",node=n))
        for k in ("invalidation_complete","backing","mapping","fence","kfd_resume","graphics","compute","admit"):
            self.assertTrue(self.send(k),k)
    def test_healthy(self):
        self.healthy()
    def test_deferred_not_ready(self):
        self.start()
        self.assertFalse(self.send("map_queue",node="a"))
        self.assertFalse(self.send("admit"))
    def test_partial_failure_quarantine(self):
        self.send("hardware"); self.send("start",node="a")
        self.send("start",node="b",rc=-5)
        self.assertEqual(self.r.quarantined,{"a","b"})
        self.assertFalse(self.send("writer_release"))
        self.send("reset")
        self.assertEqual(self.r.quarantined,{"a","b"})
    def test_early_notifier_return(self):
        self.send("invalidate_begin",range="a")
        self.send("invalidate_begin",range="b")
        self.send("invalidate_return",range="b")
        self.assertTrue(self.r.state.error)
    def test_failed_quiesce(self):
        self.send("invalidate_begin",range="a")
        self.send("quiesce",rc=-5)
        self.assertFalse(self.send("invalidation_complete"))
    def test_stale_epoch(self):
        self.healthy(); e=self.r.epoch
        self.send("invalidate_begin",range="a")
        self.assertFalse(self.send("fence",epoch=e))
        self.assertFalse(self.r.state.admitted)
    def test_wrong_identity(self):
        self.assertFalse(self.send("hardware",scope=replace(self.r.scope,bo="other")))
    def test_stale_context(self):
        self.healthy(); self.send("reset")
        with self.assertRaises(ValueError): self.r.rebind(self.r.scope)
    def test_retire_exact_set(self):
        self.start(); self.send("reset")
        self.assertFalse(self.send("dma_retired",nodes=["a"]))
        self.assertTrue(self.send("dma_retired",nodes=["a","b"]))
    def test_serialized_quiesce(self):
        self.send("invalidate_begin",range="a")
        self.send("invalidate_begin",range="b")
        self.assertTrue(self.send("quiesce"))
        self.assertTrue(self.send("invalidate_return",range="b"))
        self.assertFalse(self.send("invalidation_complete"))
        self.assertTrue(self.send("invalidate_return",range="a"))
        self.assertTrue(self.send("invalidation_complete"))
