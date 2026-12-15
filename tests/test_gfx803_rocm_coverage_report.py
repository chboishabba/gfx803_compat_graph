"""Offline contract tests for source-bound ten-layer ROCm evidence aggregation."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/"scripts/gfx803_rocm_coverage_report.py"
spec=importlib.util.spec_from_file_location("gfx803_rocm_coverage_report",SRC)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class CoverageReportTests(unittest.TestCase):
    def catalog(self):
        return json.loads((ROOT/"qualification/rocm_layers_v1.json").read_text())

    def test_no_receipts_retains_opinfo_and_nine_unqualified(self):
        report=mod.aggregate(self.catalog(),[])
        self.assertEqual(len(report["layers"]),10)
        self.assertEqual(report["layers"]["pytorch-opinfo"]["passed_opinfo"],1583)
        self.assertEqual(report["layers"]["pytorch-opinfo"]["historical_upstream_skips"],183)
        self.assertEqual(report["layers"]["miopen"]["status"],"unqualified-in-this-aggregation")
        self.assertFalse(report["all_rocm_apis_qualified"])
        self.assertFalse(report["release_admitted"])

    def test_ctest_case_inventory_join(self):
        with tempfile.TemporaryDirectory() as td:
            file=Path(td)/"matrix.json"
            row={"schema":1,"layer":"hip-runtime",
                 "all_discovered_tests":["memcpy","stream","event"],
                 "cases":{"memcpy":{"status":"ctest-pass"},
                          "stream":{"status":"ctest-fail"},
                          "event":{"status":"unassayed"}},
                 "rocm_root":"/nix/store/123-test-runtime",
                 "release_admitted":False,"gpu_validated":False,
                 "runtime_coherence_verified":False}
            file.write_text(json.dumps(row))
            report=mod.aggregate(self.catalog(),[("hip-runtime",file)])
            info=report["layers"]["hip-runtime"]
            self.assertEqual(info["passed_ctest_reports"],1)
            self.assertEqual(info["failed_or_faulted"],1)
            self.assertEqual(info["unassayed"],1)
            self.assertFalse(info["runtime_coherence_verified"])

    def test_promoted_source_receipt_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            file=Path(td)/"matrix.json"
            file.write_text(json.dumps({"schema":1,"layer":"miopen",
                "all_discovered_tests":["conv"],"cases":{"conv":{"status":"ctest-pass"}},
                "release_admitted":True,"gpu_validated":False,
                "rocm_root":"/nix/store/mock"}))
            with self.assertRaises(ValueError):
                mod.aggregate(self.catalog(),[("miopen",file)])

    def test_duplicate_and_foreign_cases_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            file=Path(td)/"matrix.json"
            file.write_text(json.dumps({"schema":1,"layer":"miopen",
                "all_discovered_tests":["conv"],"cases":{"not-conv":{"status":"ctest-pass"}},
                "release_admitted":False,"gpu_validated":False,
                "rocm_root":"/nix/store/mock"}))
            with self.assertRaises(ValueError):
                mod.aggregate(self.catalog(),[("miopen",file)])

    def test_schaka_execution_and_numeric_validation_remain_distinct(self):
        with tempfile.TemporaryDirectory() as td:
            file=Path(td)/"matrix.json"
            ids=["bf16","fp16","fp32","i8"]
            row={"schema":1,"suite":"triton-dot",
                 "schaka_sha":"8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78",
                 "selected":ids,
                 "cases":{name:{"status":"numeric-unqualified"} for name in ids},
                 "rocm_root":"/nix/store/123-test-runtime",
                 "release_admitted":False,"gpu_validated":False}
            file.write_text(json.dumps(row))
            report=mod.aggregate(self.catalog(),[],[("triton-dot",file)])
            self.assertEqual(report["source_suite_receipts_count"],1)
            source=report["layers"]["triton"]["source_owned_direct_suites"][0]
            self.assertEqual(source["execution_only_numeric_unqualified"],4)
            self.assertEqual(source["source_verified_pass"],0)
            self.assertFalse(report["all_rocm_apis_qualified"])

    def test_schaka_suite_rejects_wrong_source_identity(self):
        with tempfile.TemporaryDirectory() as td:
            file=Path(td)/"matrix.json"
            file.write_text(json.dumps({"schema":1,"suite":"triton-dot",
                "schaka_sha":"wrong","selected":["bf16","fp16","fp32","i8"],
                "cases":{x:{"status":"numeric-unqualified"} for x in
                         ("bf16","fp16","fp32","i8")},
                "rocm_root":"/nix/store/mock",
                "gpu_validated":False,"release_admitted":False}))
            with self.assertRaises(ValueError):
                mod.aggregate(self.catalog(),[],[("triton-dot",file)])

    def test_source_bound_miopen_sweeps_aggregate_without_release(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"matrix.json"
            row={"schema":1,
                 "source_sha":"8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78",
                 "rocm_root":"/nix/store/mock",
                 "selected":["activ_sweep","conv:SolverA"],
                 "cases":{"activ_sweep":{"status":"passed","tested":120},
                          "conv:SolverA":{"status":"empty-results"}},
                 "gpu_validated":False,"release_admitted":False,
                 "runtime_coherence_verified":False}
            path.write_text(json.dumps(row))
            report=mod.aggregate(self.catalog(),[],[],path)
            self.assertEqual(report["miopen_receipt_count"],1)
            direct=report["layers"]["miopen"]["source_owned_direct_suites"][0]
            self.assertEqual(direct["passed_with_nonzero_applicable_cases"],1)
            self.assertEqual(direct["no_applicable_cases_or_missing_summary"],1)
            self.assertFalse(report["all_rocm_apis_qualified"])

    def test_distinct_rocr_and_kfd_original_ctest_suites_can_join(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            files=[]
            for label in ("rocrtst","kfdtest"):
                path=root/(label+".json")
                path.write_text(json.dumps({
                    "schema":1,"layer":"rocr-hsa-kfd","source_sha":"a"*40,
                    "test_dir":"/configured/"+label,
                    "discovery_sha256":label,
                    "all_discovered_tests":[label+"-test"],
                    "cases":{label+"-test":{"status":"ctest-pass"}},
                    "rocm_root":"/nix/store/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-staged-rocm",
                    "release_admitted":False,"gpu_validated":False}))
                files.append(("rocr-hsa-kfd",path))
            data=mod.aggregate(self.catalog(),files)
            layer=data["layers"]["rocr-hsa-kfd"]
            self.assertEqual(len(layer["ctest_suites"]),2)
            self.assertEqual(layer["passed_ctest_reports"],2)
            self.assertEqual(layer["discovered_tests"],2)
            with self.assertRaises(ValueError):
                mod.aggregate(self.catalog(),files+[files[0]])

    def test_native_smoke_receipt_not_promoted_to_vendor_api_coverage(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"matrix.json"
            cases=["hip:h2d-d2h","hip:stream-event-copy","hip:kernel-dispatch",
                   "hip:pinned-host-copy","hsa:agent-enumeration",
                   "hsa:signal-wait","hsa:queue-create-destroy"]
            p.write_text(json.dumps({
                "schema":1,"case_order":cases,
                "results":{k:{"status":"passed"} for k in cases},
                "rocm_prefix":"/nix/store/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-staged-rocm/core-10.1",
                "release_admitted":False,"gpu_validated":False}))
            result=mod.aggregate(self.catalog(),[],[],None,p)
            self.assertEqual(result["native_runtime_receipt_count"],1)
            self.assertEqual(result["layers"]["hip-runtime"]["source_owned_direct_suites"][0]
                             ["source_verified_pass"],4)
            self.assertEqual(result["layers"]["rocr-hsa-kfd"]["source_owned_direct_suites"][0]
                             ["source_verified_pass"],3)
            self.assertFalse(result["all_rocm_apis_qualified"])

    def test_existing_operator_reports_join_without_api_or_release_promotion(self):
        directory=ROOT/"docs/receipts"
        paths=[directory/name for name in (
            "gfx803_topk_reviewed_publication_operator_20261214.json",
            "gfx803_nix_radv_full_source_campaign_operator_20261214.json",
            "gfx803_topk_postfault_experiment_operator_20261214.json")]
        data=mod.aggregate(self.catalog(),[],operator_receipts=paths)
        self.assertEqual(data["operator_observation_count"],3)
        op=data["layers"]["pytorch-opinfo"]
        self.assertEqual(op["passed_opinfo"],1583)
        self.assertEqual(op["operator_reported_observations"][0]["qualified_cases"],[2,3,6,7,8])
        workload=data["layers"]["composed-workloads"]["operator_reported_observations"][0]
        self.assertEqual(workload["backend"],"Vulkan/RADV (not HIP)")
        self.assertFalse(workload["duration_completed"])
        self.assertTrue(workload["invalid_readout_stop"])
        recovery=data["layers"]["rocr-hsa-kfd"]["operator_reported_observations"][0]
        self.assertFalse(recovery["physical_retirement_certified"])
        self.assertFalse(recovery["normal_lease_admitted"])
        self.assertEqual(data["runtime_roots"],[])
        self.assertFalse(data["release_admitted"])
        with self.assertRaises(ValueError):
            mod.aggregate(self.catalog(),[],operator_receipts=paths+[paths[0]])

    def test_operator_report_cannot_promote_unqualified_case(self):
        path=ROOT/"docs/receipts/gfx803_topk_reviewed_publication_operator_20261214.json"
        row=json.loads(path.read_text())
        row["cases"][0]["reviewed_status"]="ok"
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/"bad.json"
            f.write_text(json.dumps(row))
            with self.assertRaises(ValueError):
                mod.aggregate(self.catalog(),[],operator_receipts=[f])

    def test_reviewed_followup_joins_only_exact_artifact_and_original_partition(self):
        directory=ROOT/"docs/receipts"
        prior=directory/"gfx803_topk_reviewed_publication_operator_20261214.json"
        follow=directory/"gfx803_topk_reviewed_followup_20261215/operator.json"
        for paths in ([prior,follow],[follow,prior]):
            data=mod.aggregate(self.catalog(),[],operator_receipts=paths)
            op=data["layers"]["pytorch-opinfo"]
            rows=op["operator_reported_observations"]
            f=next(x for x in rows if x["schema"].endswith("followup.operator.v1"))
            self.assertEqual(f["combined_reported_case_ids"],list(range(9)))
            self.assertEqual(f["qualified_cases"],[0,1,4,5])
            self.assertEqual([x["warmups"] for x in f["combined_campaign_protocols"]],[10,5])
            self.assertFalse(f["complete_schaka_benchmark"])
            self.assertFalse(f["matched_nine_case_ab"])
            self.assertFalse(f["raw_plan_and_acceptance_retrieved"])
            self.assertFalse(f["physical_retirement_certified"])
            self.assertEqual(op["passed_opinfo"],1583)
            self.assertFalse(data["release_admitted"])
        data=mod.aggregate(self.catalog(),[],operator_receipts=[follow])
        f=data["layers"]["pytorch-opinfo"]["operator_reported_observations"][0]
        self.assertNotIn("combined_reported_case_ids",f)

    def test_reviewed_followup_negative_controls(self):
        directory=ROOT/"docs/receipts"
        prior=directory/"gfx803_topk_reviewed_publication_operator_20261214.json"
        follow=directory/"gfx803_topk_reviewed_followup_20261215/operator.json"
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"followup.json"
            for key in ("physical_retirement_certified","release_admitted","matched_nine_case_ab"):
                row=json.loads(follow.read_text())
                row[key]=True
                path.write_text(json.dumps(row))
                with self.assertRaises(ValueError):
                    mod.aggregate(self.catalog(),[],operator_receipts=[prior,path])
            row=json.loads(follow.read_text())
            row["cases"][0]["indices_ok"]=False
            path.write_text(json.dumps(row))
            with self.assertRaises(ValueError):
                mod.aggregate(self.catalog(),[],operator_receipts=[prior,path])
            row=json.loads(follow.read_text())
            row["cases"][0]["shape"]="3x4"
            path.write_text(json.dumps(row))
            with self.assertRaises(ValueError):
                mod.aggregate(self.catalog(),[],operator_receipts=[prior,path])
            row=json.loads(follow.read_text())
            row["hip_member_sha256"]="f"*64
            path.write_text(json.dumps(row))
            result=mod.aggregate(self.catalog(),[],operator_receipts=[prior,path])
            self.assertNotIn("combined_reported_case_ids",
                result["layers"]["pytorch-opinfo"]["operator_reported_observations"][1])

    def test_source_compiles(self):
        compile(SRC.read_text(),str(SRC),"exec")

if __name__=="__main__":unittest.main()
