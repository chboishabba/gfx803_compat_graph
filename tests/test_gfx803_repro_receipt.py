import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_memory_progress import payload_receipt,audit_gpu,GPU_STAGES

class Repro(unittest.TestCase):
    def rows(self,observed=b"abc"):
        p=dict(stage="preflight",schema=2,boot_id="b",lane="h2d",iterations=1,pid=1,monotonic_ns=0)
        scope=dict(boot_id="b",run_id="r",backend="hip",lane="h2d")
        r=dict(scope,stage="runtime",schema=2,iterations=1,pid=1,monotonic_ns=1)
        receipt=payload_receipt(b"abc",observed)
        rows=[p,r]
        for i,s in enumerate(GPU_STAGES,2):
            extra=dict(expected_sha256=receipt["expected_sha256"]) if s=="allocated" else receipt if s=="verified" else {}
            rows.append(dict(scope,stage=s,operation=0,monotonic_ns=i,**extra))
        rows.append(dict(scope,stage="run_end",operation=-1,monotonic_ns=10,ok=receipt["ok"],first_failed_operation=0))
        return rows
    def test_valid(self):
        self.assertEqual(audit_gpu(self.rows())["status"],"payloads_verified")
    def test_first_bad_byte(self):
        x=audit_gpu(self.rows(b"axc"))
        self.assertEqual((x["status"],x["first_mismatch"]),("payload_divergence",1))
    def test_missing_readback(self):
        x=audit_gpu(self.rows()[:-2])
        self.assertEqual((x["status"],x["next_stage"]),("incomplete_observation","verified"))
    def test_api_not_completion(self):
        self.assertEqual(audit_gpu(self.rows()[:6])["next_stage"],"completed")
    def test_mixed_identity(self):
        x=self.rows();x[4]["run_id"]="different"
        self.assertEqual(audit_gpu(x)["status"],"invalid_receipt")
    def test_false_success(self):
        x=self.rows(b"axc");x[-2]["ok"]=True
        self.assertEqual(audit_gpu(x)["status"],"invalid_receipt")
    def test_no_runtime(self):
        self.assertEqual(audit_gpu(self.rows()[:1])["next_stage"],"runtime")
    def test_no_footer(self):
        self.assertEqual(audit_gpu(self.rows()[:-1])["next_stage"],"run_end")
    def test_length(self):
        self.assertEqual(payload_receipt(b"abc",b"ab")["first_mismatch"],2)
    def test_extra_after_failure(self):
        x=self.rows(b"axc");x.append(x[-1])
        self.assertEqual(audit_gpu(x)["status"],"invalid_receipt")
