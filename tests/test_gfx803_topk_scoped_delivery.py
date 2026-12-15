"""CPU-only policy and immutable-reference controls. No GPU or real lease."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import gfx803_topk_scoped_readmission as s
import gfx803_topk_reviewed_delivery as d

class Readmission(unittest.TestCase):
    def plan(self):
        return dict(schema="gfx803.topk-scoped-readmission-plan.v1",scope="original",
            boot_id=s.x.BOOT,device=s.x.DEVICE,blocked_lease_sha256=s.LEASE_SHA,
            cases=list(s.CASES),warmup=10,iterations=50,timeout=90,normal_lease_admitted=False,
            physical_retirement_certified=False,gpu_executed=False,reviewed_build=None,
            original_scope=None)
    def test_exact_scope(self):
        p=self.plan()
        self.assertEqual(s.validate_scope(p),p)
        for k,v in (("cases",[2,5]),("cases",[2]),("cases",[2,3,6,7,8,8]),
                    ("boot_id","other"),("normal_lease_admitted",True),
                    ("physical_retirement_certified",True),("timeout",91),("warmup",0),
                    ("scope","reviewed"),("scope","training")):
            with self.assertRaises(ValueError):s.validate_scope(dict(p,**{k:v}))
        s.validate_scope(dict(p,scope="reviewed",reviewed_build={},original_scope={}))
    def test_row(self):
        r=dict(s.q.bench._base(2),status="ok",values_ok=True,indices_ok=True,sorted_ok=True,
            torch="2.14.0+gitd70fd61",hip="7.16.26385",arch="gfx803",median_ms=1,min_ms=.5)
        s.row_ok(r,2)
        for k,v in (("values_ok",False),("sorted_ok",False),("indices_ok",False),
                    ("median_ms",float("nan")),("min_ms",2),("arch","gfx900"),("case",3)):
            with self.assertRaises(ValueError):s.row_ok(dict(r,**{k:v}),2)
    def test_refs(self):
        digest="sha256:"+"1"*64
        self.assertEqual(d.resolve_ref(d.MIG+":gfx803-rocm10.1",d.MIG,{"Digest":digest}),d.MIG+"@"+digest)
        for ref,info in (("other:tag",{"Digest":digest}),(d.MIG+":tag",{}),
                         (d.MIG+"@sha256:"+"2"*64,{"Digest":digest})):
            with self.assertRaises(ValueError):d.resolve_ref(ref,d.MIG,info)
