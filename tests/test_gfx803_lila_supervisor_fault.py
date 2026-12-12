"""Advisory parent-latch handoff; no hardware interaction."""
import json,hashlib,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_recovery_evidence import lila_fault_handoff

class SupervisorFault(unittest.TestCase):
    def test_parent_latch_never_claims_child_identity_or_recovery(self):
        raw=json.dumps(dict(schema="x369.supervisor-fault.v1",device="0000:01:00.0",
            boot_id="boot",pid=123,kernel_cursor="cursor",previous_attempt_id="old",
            reason="termination_required",physical_retirement_certified=False)).encode()
        q=lila_fault_handoff(raw,b"journal")
        self.assertEqual(q["supervisor_fault_sha256"],hashlib.sha256(raw).hexdigest())
        self.assertEqual(q["previous_attempt_id"],"old")
        self.assertIsNone(q["actual_child_attempt_id"])
        self.assertIsNone(q["fault_generation"])
        self.assertFalse(q["recovery_admitted"])
        self.assertFalse(q["physical_retirement_certified"])
        self.assertEqual(q["gpu_commands"],0)
        with self.assertRaises(ValueError):lila_fault_handoff(raw,b"journal",object())
    def test_invalid_latch_refuses(self):
        raw=json.dumps(dict(schema="x369.supervisor-fault.v1",reason="termination_required",
            physical_retirement_certified=True,pid=1)).encode()
        with self.assertRaises(ValueError):lila_fault_handoff(raw,b"")

if __name__=="__main__":unittest.main()
