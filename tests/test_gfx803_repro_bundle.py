import json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_repro_bundle import stream,host_coverage,close_capture
from gfx803_memory_progress import GPU_STAGES,payload_receipt,comparison_plan

class Bundle(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out=Path(self.tmp.name)
        self.sup=dict(boot_id="ab",worker_start_ns=1000,worker_end_ns=50000,
                      worker_pid=7,worker_rc=0,status="worker_returned",observer_rc=0,
                      kernel_follower_alive_at_end=True,kernel_writer_drained=True,arm_name="h2d_base")
        scope=dict(boot_id="ab",run_id="r",lane="h2d",backend="hip")
        conf=dict(comparison_plan()["arms"]["h2d_base"]);conf["bytes"]=conf.pop("size");conf.pop("lane")
        memory=[dict(stage="preflight",schema=2,boot_id="ab",lane="h2d",iterations=3,pid=7,monotonic_ns=2000),
                dict(scope,stage="runtime",schema=2,pid=7,monotonic_ns=3000,**conf)]
        for i in range(3):
            data=bytes((j%241+i)%241 for j in range(4096))
            receipt=payload_receipt(data,data)
            for stage in GPU_STAGES:
                extra=dict(expected_sha256=receipt["expected_sha256"]) if stage=="allocated" else receipt if stage=="verified" else {}
                memory.append(dict(scope,stage=stage,operation=i,monotonic_ns=1000*(len(memory)+2),**extra))
        memory.append(dict(scope,stage="run_end",operation=-1,ok=True,monotonic_ns=30000))
        self.host=[dict(event="host_sample",boot_id="ab",seq=i,dropped_before=0,monotonic_ns=t,end_ns=t+10) for i,t in enumerate((100,51000))]
        self.host.append(dict(event="host_capture_end",samples_attempted=2,dropped=0))
        self.write("memory",memory);self.write("host",self.host)
        self.write("kernel",[dict(_BOOT_ID="ab",__MONOTONIC_TIMESTAMP="0",MESSAGE="initial")])
    def write(self,name,rows):
        (self.out/(name+".jsonl")).write_text("".join(json.dumps(r)+"\n" for r in rows))
    def close(self):return close_capture(self.out,self.sup)
    def test_complete(self):
        self.assertEqual(self.close()["status"],"finite_observation_complete")
    def test_torn_tail(self):
        with (self.out/"memory.jsonl").open("a") as f:f.write("{")
        r=self.close()
        self.assertIn("capture_missing_or_damaged",r["reasons"])
        self.assertEqual(r["audit"]["status"],"payloads_verified")
    def test_bad_middle_prefix(self):
        p=self.out/"kernel.jsonl";p.write_text('{}\n{\n{}\n')
        rows,meta=stream(p)
        self.assertEqual(rows,[{}]);self.assertEqual(meta["malformed_lines"],[2])
    def test_host_gap(self):
        self.host[1]["seq"]=2;self.write("host",self.host)
        self.assertIn("host_coverage_incomplete",self.close()["reasons"])
    def test_wrong_pid(self):
        self.sup["worker_pid"]=8
        self.assertIn("worker_scope_unconfirmed",self.close()["reasons"])
    def test_fault_after_success(self):
        self.write("kernel",[dict(_BOOT_ID="ab",__MONOTONIC_TIMESTAMP="51",MESSAGE="ring gfx timeout")])
        r=self.close()
        self.assertIn("incident_pattern_observed",r["reasons"])
        self.assertEqual(r["correlation"]["events"][0]["phase"],"post_worker")
    def test_writer_failure(self):
        self.sup["kernel_writer_drained"]=False
        self.assertIn("kernel_capture_incomplete",self.close()["reasons"])
    def test_interrupted(self):
        self.sup.pop("worker_end_ns");self.sup["status"]="interrupted_or_running"
        self.assertIn("worker_not_successful",self.close()["reasons"])
    def test_wrong_arm(self):
        self.sup["arm_name"]="d2h_base"
        self.assertIn("arm_configuration_mismatch",self.close()["reasons"])
