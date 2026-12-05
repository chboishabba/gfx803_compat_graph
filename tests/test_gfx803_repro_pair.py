import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_memory_progress import comparison_plan,compare_gpu,payload_receipt,GPU_STAGES
from gfx803_memory_runtime import FAMILIES,pci_identity

class Pair(unittest.TestCase):
    def rows(self,arm,run_id):
        conf=dict(comparison_plan()["arms"][arm])
        conf["bytes"]=conf.pop("size")
        device=dict(bdf="0000:01:00.0",boot_vga="0")
        manifest={k:"a"*64 for k in FAMILIES}
        scope=dict(boot_id="b",run_id=run_id,backend="hip",lane=conf["lane"])
        rows=[dict(stage="preflight",schema=2,boot_id="b",lane=conf["lane"],iterations=3,pid=1,
                   monotonic_ns=0,runtime_manifest=manifest,device_identity=device),
              dict(scope,stage="runtime",schema=2,pid=1,monotonic_ns=1,
                   runtime_identity={k:dict(sha256=h) for k,h in manifest.items()},
                   device_identity=device,kernel="k",arch="gfx803",torch="t",hip="h",environment={},**{k:v for k,v in conf.items() if k!="lane"})]
        for i in range(3):
            expected=bytes((j%241+i)%241 for j in range(conf["bytes"]))
            receipt=payload_receipt(expected,expected)
            for s in GPU_STAGES:
                extra=dict(bytes=conf["bytes"],expected_sha256=receipt["expected_sha256"]) if s=="allocated" else receipt if s=="verified" else {}
                rows.append(dict(scope,stage=s,operation=i,monotonic_ns=len(rows),**extra))
        rows.append(dict(scope,stage="run_end",operation=-1,monotonic_ns=len(rows),ok=True))
        return rows
    def check(self,a,b):
        return compare_gpu(a,b,"h2d_base","h2d_pinned")
    def test_match(self):
        self.assertEqual(self.check(self.rows("h2d_base","a"),self.rows("h2d_pinned","b"))["status"],"matched_observation")
    def test_environment(self):
        a,b=self.rows("h2d_base","a"),self.rows("h2d_pinned","b")
        b[1]["environment"]={"HIP_LAUNCH_BLOCKING":"1"}
        self.assertEqual(self.check(a,b)["reason"],"unmatched_environment")
    def test_wrong_arm(self):
        self.assertEqual(self.check(self.rows("h2d_base","a"),self.rows("h2d_base","b"))["reason"],"arm_configuration_mismatch")
    def test_truncated(self):
        self.assertEqual(self.check(self.rows("h2d_base","a"),self.rows("h2d_pinned","b")[:-1])["status"],"ineligible")
    def test_device(self):
        a,b=self.rows("h2d_base","a"),self.rows("h2d_pinned","b")
        b[1]["device_identity"]={"bdf":"0000:02:00.0","boot_vga":"0"}
        self.assertEqual(self.check(a,b)["status"],"ineligible")
    def test_invalid_bdf(self):
        with self.assertRaises(ValueError):pci_identity("../bad")
    def test_wrong_payload_size(self):
        a,b=self.rows("h2d_base","a"),self.rows("h2d_pinned","b")
        next(e for e in b if e["stage"]=="verified")["observed_bytes"]=3
        self.assertEqual(self.check(a,b)["reason"],"incorrect_payload_size")
    def test_same_wrong_oracle(self):
        a,b=self.rows("h2d_base","a"),self.rows("h2d_pinned","b")
        for rows in (a,b):
            receipt=payload_receipt(b"x"*4096,b"x"*4096)
            next(e for e in rows if e["stage"]=="allocated")["expected_sha256"]=receipt["expected_sha256"]
            next(e for e in rows if e["stage"]=="verified").update(receipt)
        self.assertEqual(self.check(a,b)["reason"],"incorrect_expected_payload")
