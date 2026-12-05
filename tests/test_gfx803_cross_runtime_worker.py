import sys,struct,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_cross_runtime_worker import execute,ROUTE_OWNERS,initial
from gfx803_cross_runtime import expected

class FakeOwner:
    def __init__(self,wrong=False):self.x=None;self.wrong=wrong;self.calls=[]
    def upload(self,x):self.x=x;self.calls.append("upload");return {}
    def gemm(self):
        self.calls.append("gemm")
        self.x=struct.pack("<1024f",*(v*(3 if self.wrong else 2) for v in struct.unpack("<1024f",self.x)))
        return {}
    def read(self):self.calls.append("read");return self.x,{}

class Routes(unittest.TestCase):
    def run_route(self,route,wrong=False):
        owners={n:FakeOwner(wrong and n=="hip") for n in set(ROUTE_OWNERS[route])}
        events=[];payloads=[]
        ok=execute(route,owners,lambda stage,**kw:events.append(dict(stage=stage,**kw)),
                   lambda i,role,raw:payloads.append((i,raw)))
        return ok,events,payloads,owners
    def test_vulkan(self):
        ok,events,payloads,owners=self.run_route("vulkan")
        self.assertTrue(ok);self.assertEqual(payloads,[(i,expected(i)) for i in range(6)])
        self.assertEqual(owners["vulkan"].calls.count("gemm"),2)
    def test_coupled(self):
        ok,events,payloads,owners=self.run_route("coupled")
        self.assertTrue(ok);self.assertEqual(payloads,[(i,expected(i)) for i in range(6)])
        self.assertEqual([e["owner"] for e in events if e["stage"]=="verified"],list(ROUTE_OWNERS["coupled"]))
        self.assertEqual(owners["hip"].calls.count("gemm"),1)
    def test_first_divergence(self):
        ok,events,payloads,owners=self.run_route("coupled",True)
        self.assertFalse(ok);self.assertEqual(len(payloads),4)
        self.assertEqual(events[-1]["first_failed_operation"],3)
        self.assertEqual(owners["vulkan"].calls.count("upload"),1)
    def test_missing_owner(self):
        with self.assertRaises(ValueError):execute("coupled",{"vulkan":FakeOwner()},lambda *a,**kw:None,lambda *a:None)
