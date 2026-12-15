import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_cross_runtime import expected,raw_payloads,scoped_host,ROLES
from gfx803_host_progress_join import memory_gauges,memory_counter_delta

class CrossRuntime(unittest.TestCase):
    def test_oracle(self):
        import struct
        self.assertEqual(struct.unpack("<3f",expected(0)[:12]),(-6.,-4.,-2.))
        self.assertEqual(struct.unpack("<3f",expected(3)[:12]),(-12.,-8.,-4.))
    def test_payload_prefix(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/"00-gemm.f32").write_bytes(expected(0))
            (p/"01-d2h.f32").write_bytes(bytes(4096))
            (p/"02-h2d.f32").write_bytes(expected(2))
            r=raw_payloads(p)
            self.assertEqual([x["ok"] for x in r["operations"]],[True,False])
    def test_wrong_size(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/"00-gemm.f32").write_bytes(b"x")
            self.assertEqual(raw_payloads(p)["status"],"unqualified")
    def test_gauges(self):
        raw="MemTotal: 100 kB\nMemAvailable: 20 kB\nSwapTotal: 50 kB\nSwapFree: 5 kB"
        self.assertEqual(memory_gauges(raw)["swap_used_fraction"],.9)
        self.assertIsNone(memory_gauges("MemTotal: 100 kB"))
    def test_counter_gauge_separation(self):
        self.assertEqual(memory_counter_delta("nr_free_pages 1\npswpin 4","nr_free_pages 2\npswpin 9"),{"pswpin":5})
    def sample(self,n,t,boot="b"):
        return dict(event="host_sample",boot_id=boot,seq=n,monotonic_ns=t,end_ns=t+1,
            dropped_before=0,tasks=[],raw={"meminfo":"MemTotal: 100 kB\nMemAvailable: 20 kB\nSwapTotal: 50 kB\nSwapFree: 5 kB",
                "pressure/memory":f"some total={n*10}\nfull total={n*2}"})
    def test_bracket(self):
        r=scoped_host([self.sample(0,0),self.sample(1,10)],"b",2,9,20)
        self.assertEqual(r["status"],"bracketed_samples")
        self.assertEqual(r["memory_psi_us"],{"some":10,"full":2})
    def test_old_and_cross_boot(self):
        self.assertEqual(scoped_host([self.sample(0,0),self.sample(1,10)],"b",20,30,20)["status"],"unobserved")
        self.assertEqual(scoped_host([self.sample(0,0),self.sample(1,10,"c")],"b",2,9,20)["status"],"unobserved")
    def test_long_gap(self):
        self.assertEqual(scoped_host([self.sample(0,0),self.sample(1,100)],"b",2,9,20)["status"],"unobserved")
