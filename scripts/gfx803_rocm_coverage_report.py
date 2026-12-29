#!/usr/bin/env python3
"""Aggregate separate original ROCm-layer receipts without inventing API coverage.

Join configured CTest receipts from the source-pinned qualification runner.
The OpInfo baseline is an explicitly marked, committed source-bound summary.
No amount of CTest passes sets GPU or release admission.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

try:
    from scripts.gfx803_operator_observations import observations
except ModuleNotFoundError:
    from gfx803_operator_observations import observations

CATALOG=Path(__file__).resolve().parents[1]/"qualification/rocm_layers_v1.json"
STATUSES={"unassayed","interrupted","ctest-pass","ctest-fail","fault","timeout"}

def hashfile(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def aggregate(catalog,inputs,schaka_receipts=(),miopen_receipt=None,native_receipt=None,operator_receipts=()):
    layers=catalog["layers"]
    by_id={x["id"]:x for x in layers}
    if len(by_id)!=10 or len(layers)!=10:
        raise ValueError("expected ten distinct source-owned layers")
    baseline=catalog["observed_baseline"]
    summary={}
    for entry in layers:
        name=entry["id"]
        summary[name]={"origin":entry["origin"],"status":"unqualified-in-this-aggregation",
                       "discovered_tests":0,"executed_tests":0,
                       "passed_ctest_reports":0,"failed_or_faulted":0,
                       "unassayed":None,"source_receipt":None}
    summary["pytorch-opinfo"].update({
        "status":"partial-original-OpInfo-hardware-evidence",
        "discovered_tests":sum(baseline[k] for k in
             ("opinfo_pass","opinfo_original_skips","opinfo_fail",
              "opinfo_fault_candidates","opinfo_interruption")),
        "executed_tests":baseline["opinfo_pass"]+baseline["opinfo_original_skips"]+
                         baseline["opinfo_fail"]+baseline["opinfo_fault_candidates"]+
                         baseline["opinfo_interruption"],
        "passed_opinfo":baseline["opinfo_pass"],
        "historical_upstream_skips":baseline["opinfo_original_skips"],
        "fault_candidates":baseline["opinfo_fault_candidates"],
        "failed_or_faulted":baseline["opinfo_fail"]+baseline["opinfo_fault_candidates"],
        "unassayed":0,
        "source_receipt":baseline["opinfo_raw_matrix_sha256"]})
    profiles=set()
    for name,path in inputs:
        if name not in by_id or name=="pytorch-opinfo":
            raise ValueError("unknown or duplicate-existing OpInfo suite: "+name)
        raw=path.read_bytes()
        data=json.loads(raw)
        if data.get("schema")!=1 or data.get("layer")!=name:
            raise ValueError("wrong source-layer receipt: "+name)
        cases=data.get("cases")
        ids=data.get("all_discovered_tests")
        if not isinstance(cases,dict) or not isinstance(ids,list) or not ids:
            raise ValueError("missing installed CTest inventory")
        if set(ids)!=set(cases) or len(ids)!=len(set(ids)):
            raise ValueError("original test inventory/case mismatch")
        if any(not isinstance(v,dict) or v.get("status") not in STATUSES
               for v in cases.values()):
            raise ValueError("invalid original case status")
        if data.get("release_admitted") is not False or data.get("gpu_validated") is not False:
            raise ValueError("unexpected promotion in original source receipt")
        root=data.get("rocm_root")
        if not isinstance(root,str) or not root.startswith("/nix/store/"):
            raise ValueError("missing selected immutable runtime root")
        profiles.add(root)
        counts=Counter(v["status"] for v in cases.values())
        complete=len(ids)-counts["unassayed"]-counts["interrupted"]
        target=summary[name]
        exact_identity=(data.get("source_sha"),data.get("test_dir"),
                        data.get("discovery_sha256"),root)
        if any(row["identity"]==list(exact_identity) for row in target.get("ctest_suites",[])):
            raise ValueError("duplicate CTest source/build/test universe for layer "+name)
        suite={"identity":list(exact_identity),
               "discovered_tests":len(ids),"executed_tests":complete,
               "passed_ctest_reports":counts["ctest-pass"],
               "failed_or_faulted":counts["ctest-fail"]+counts["fault"]+counts["timeout"],
               "unassayed":counts["unassayed"],"interrupted":counts["interrupted"],
               "source_receipt":hashlib.sha256(raw).hexdigest(),
               "rocm_root":root,"source_sha":data.get("source_sha"),
               "test_dir":data.get("test_dir"),
               "runtime_coherence_verified":data.get("runtime_coherence_verified") is True}
        target.setdefault("ctest_suites",[]).append(suite)
        for count in ("discovered_tests","executed_tests","passed_ctest_reports","failed_or_faulted"):
            target[count]+=suite[count]
        target["unassayed"]=sum(x["unassayed"] for x in target["ctest_suites"])
        target["interrupted"]=sum(x["interrupted"] for x in target["ctest_suites"])
        target["status"]="installed-CTest-receipt-partial" if any(
            x["unassayed"]+x["interrupted"] for x in target["ctest_suites"]
            ) else "installed-CTest-results-not-API-coverage"
        target["source_receipt"]="multiple-original-suites" if len(target["ctest_suites"])>1 else suite["source_receipt"]
        target["rocm_root"]=root if len({x["rocm_root"] for x in target["ctest_suites"]})==1 else "mixed-roots-unqualified"
        target["runtime_coherence_verified"]=all(
            x["runtime_coherence_verified"] for x in target["ctest_suites"])
    direct_mapping={"fp16-gemm":"rocblas-hipblas","triton-dot":"triton"}
    seen_direct=set()
    direct_states={"unassayed","interrupted","fault","timeout",
                   "source-verified-pass","numeric-unqualified",
                   "source-reported-fail","unparseable"}
    for suite,path in schaka_receipts:
        if suite not in direct_mapping or suite in seen_direct:
            raise ValueError("unknown/duplicate pinned Schaka source suite")
        seen_direct.add(suite)
        raw=path.read_bytes()
        record=json.loads(raw)
        ids=record.get("selected")
        cases=record.get("cases")
        expected=27 if suite=="fp16-gemm" else 4
        if record.get("schema")!=1 or record.get("suite")!=suite or (
            record.get("schaka_sha")!="8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78"):
            raise ValueError("untrusted Schaka suite provenance")
        if not isinstance(ids,list) or len(ids)!=expected or len(set(ids))!=len(ids):
            raise ValueError("incomplete source-owned suite identity")
        if not isinstance(cases,dict) or set(cases)!=set(ids):
            raise ValueError("source-owned case inventory mismatch")
        if any(not isinstance(v,dict) or v.get("status") not in direct_states
               for v in cases.values()):
            raise ValueError("invalid original Schaka suite outcome")
        if record.get("release_admitted") is not False or record.get("gpu_validated") is not False:
            raise ValueError("source suite unexpectedly promoted")
        root=record.get("rocm_root")
        if not isinstance(root,str) or not root.startswith("/nix/store/"):
            raise ValueError("source suite lacks selected ROCm closure")
        profiles.add(root)
        counts=Counter(v["status"] for v in cases.values())
        target=summary[direct_mapping[suite]]
        target.setdefault("source_owned_direct_suites",[]).append({
            "suite":suite,"cases":len(ids),
            "source_verified_pass":counts["source-verified-pass"],
            "execution_only_numeric_unqualified":counts["numeric-unqualified"],
            "fault_or_failed":sum(counts[s] for s in ("fault","timeout",
                                                     "source-reported-fail","unparseable")),
            "unassayed":counts["unassayed"],
            "receipt_sha256":hashlib.sha256(raw).hexdigest(),
            "rocm_root":root})
        target["status"]="direct-suite-evidence-plus-other-unqualified-APIs"
    if miopen_receipt is not None:
        raw=miopen_receipt.read_bytes()
        record=json.loads(raw)
        ids=record.get("selected")
        cases=record.get("cases")
        if (record.get("schema")!=1 or
            record.get("source_sha")!="8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78"
            or record.get("release_admitted") is not False
            or record.get("gpu_validated") is not False):
            raise ValueError("invalid original MIOpen source and admission")
        if (not isinstance(ids,list) or not ids or len(ids)!=len(set(ids))
            or not isinstance(cases,dict) or set(ids)!=set(cases)):
            raise ValueError("incomplete original MIOpen sweep target universe")
        allowed={"unassayed","interrupted","passed","failed","fault","timeout",
                 "empty-results","missing-binary"}
        if any(not isinstance(v,dict) or v.get("status") not in allowed
               for v in cases.values()):
            raise ValueError("invalid MIOpen outcome")
        root=record.get("rocm_root")
        if not isinstance(root,str) or not root.startswith("/nix/store/"):
            raise ValueError("MIOpen receipt lacks staged Nix ROCm")
        profiles.add(root)
        counts=Counter(v["status"] for v in cases.values())
        row=summary["miopen"]
        row.setdefault("source_owned_direct_suites",[]).append({
            "suite":"schaka-miopen-original-cpp",
            "case_bundles":len(ids),
            "passed_with_nonzero_applicable_cases":counts["passed"],
            "failed":counts["failed"],
            "no_applicable_cases_or_missing_summary":counts["empty-results"],
            "faults_or_timeouts":counts["fault"]+counts["timeout"],
            "missing_binary":counts["missing-binary"],
            "unassayed":counts["unassayed"],
            "receipt_sha256":hashlib.sha256(raw).hexdigest(),
            "rocm_root":root,
            "runtime_coherence_verified":record.get("runtime_coherence_verified") is True})
        row["status"]="direct-MIOpen-sweep-results-not-complete-API-qualification"
    if native_receipt is not None:
        raw=native_receipt.read_bytes()
        record=json.loads(raw)
        expected={"hip":("h2d-d2h","stream-event-copy","kernel-dispatch","pinned-host-copy"),
                  "hsa":("agent-enumeration","signal-wait","queue-create-destroy")}
        ids=[f"{kind}:{name}" for kind,names in expected.items() for name in names]
        cases=record.get("results")
        if (record.get("schema")!=1 or not isinstance(cases,dict)
            or set(cases)!=set(ids) or record.get("case_order")!=ids
            or record.get("release_admitted") is not False
            or record.get("gpu_validated") is not False):
            raise ValueError("invalid source-owned HIP/HSA direct smoke receipt")
        allowed={"unassayed","interrupted","passed","nonzero-exit",
                 "fault","timeout","invalid-output","kernel-fault-observed"}
        if any(not isinstance(x,dict) or x.get("status") not in allowed for x in cases.values()):
            raise ValueError("bad direct HIP/HSA case result")
        prefix=record.get("rocm_prefix")
        if not isinstance(prefix,str) or not prefix.startswith("/nix/store/"):
            raise ValueError("native smoke missing Nix runtime prefix")
        profiles.add(prefix)
        for suite,layer in (("hip","hip-runtime"),("hsa","rocr-hsa-kfd")):
            rows=[cases[f"{suite}:{n}"] for n in expected[suite]]
            target=summary[layer]
            target.setdefault("source_owned_direct_suites",[]).append({
                "suite":"source-owned-"+suite+"-smoke",
                "cases":len(rows),"source_verified_pass":sum(x["status"]=="passed" for x in rows),
                "unassayed":sum(x["status"]=="unassayed" for x in rows),
                "fault_or_failed":sum(x["status"] not in ("passed","unassayed") for x in rows),
                "receipt_sha256":hashlib.sha256(raw).hexdigest(),"rocm_prefix":prefix,
                "not_equivalent_to_vendor_conformance":True})
            if not target.get("ctest_suites"):
                target["status"]="direct-smoke-evidence-broader-API-and-stability-open"
    reported=observations(operator_receipts)
    for row in reported:
        summary[row["layer"]].setdefault("operator_reported_observations",[]).append(row)
    return {"schema":1,"layers":summary,
            "operator_observation_count":len(reported),
            "source_suite_receipts_count":len(schaka_receipts),
            "miopen_receipt_count":int(miopen_receipt is not None),\n            "native_runtime_receipt_count":int(native_receipt is not None),
            "ctest_receipts_count":len(inputs),
            "different_rocm_roots":len(profiles)>1,
            "runtime_roots":sorted(profiles),
            "all_rocm_apis_qualified":False,"gpu_validated":False,
            "release_admitted":False,
            "qualification_rule":"test inventory and CTest outcomes never imply universal ROCm API, device or runtime coherence"}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt",action="append",default=[],
                   help="layer-id=/exact/path/to/original/matrix.json")
    p.add_argument("--schaka-receipt",action="append",default=[],
                   help="fp16-gemm|triton-dot=/exact/original/matrix.json")
    p.add_argument("--miopen-receipt",type=Path,default=None,
                   help="exact original Schaka MIOpen sweep matrix.json")
    p.add_argument("--native-runtime-receipt",type=Path,\n                   help="source-owned HIP/HSA isolated smoke matrix.json")\n    p.add_argument("--operator-receipt",action="append",default=[],type=Path,
                   help="typed existing operator workload summary; does not add API passes")
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args(argv)
    if a.out.exists():p.error("refuse overwriting aggregate report")
    try:
        pairs=[]
        for arg in a.receipt:
            if "=" not in arg:raise ValueError("receipt must be layer-id=path")
            name,path=arg.split("=",1)
            if not name or not path:raise ValueError("empty layer/path")
            pairs.append((name,Path(path)))
        direct=[]
        for arg in a.schaka_receipt:
            if "=" not in arg:raise ValueError("schaka receipt must be suite=path")
            suite,path=arg.split("=",1)
            if not suite or not path:raise ValueError("empty direct suite/path")
            direct.append((suite,Path(path)))
        report=aggregate(json.loads(CATALOG.read_text()),pairs,direct,a.miopen_receipt,a.native_runtime_receipt,a.operator_receipt)
    except (ValueError,OSError,KeyError,TypeError,json.JSONDecodeError) as ex:p.error(str(ex))
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"ctest_receipts":report["ctest_receipts_count"],
                      "layers":len(report["layers"]),
                      "release_admitted":False}))
if __name__=="__main__":main()
