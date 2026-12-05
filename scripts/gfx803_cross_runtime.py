#!/usr/bin/env python3
"""Offline three-route comparison of the existing GEMM/copy payload geometry.

Never imports HIP/Vulkan or starts a workload. Vulkan and coupled raw payloads
must be exported by their actual owners, not synthesized from HIP receipts.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path
from gfx803_memory_progress import audit_gpu
from gfx803_repro_bundle import stream
from gfx803_host_progress_join import analyse

ROLES=("gemm","d2h","h2d","gemm","d2h","h2d")
ROUTES=("hip","vulkan","coupled")

def expected(i):
    if type(i) is not int or not 0<=i<len(ROLES):raise ValueError("operation index")
    return struct.pack("<1024f",*((j%7-3)*(2 if i<3 else 4) for j in range(1024)))

def sha(raw):return hashlib.sha256(raw).hexdigest()

def scoped_host(rows,boot,lo,hi,max_gap_ns):
    if type(max_gap_ns) is not int or max_gap_ns<=0:raise ValueError("explicit maximum sample gap")
    if not isinstance(boot,str) or not boot or type(lo) is not int or type(hi) is not int or not 0<=lo<=hi:
        return dict(status="unobserved")
    # Use only consecutive complete sample pairs that bracket the entire
    # operation window; a lone overlap or a distant old sample is insufficient.
    samples=[r for r in rows if r.get("event")=="host_sample"]
    try:intervals=analyse(samples)["intervals"]
    except (KeyError,TypeError,ValueError):return dict(status="unobserved")
    covered=[]
    cursor=lo
    for a,b,v in zip(samples,samples[1:],intervals):
        if not v["continuous"] or v["boot_id"]!=boot:continue
        start,end=a["end_ns"],b["monotonic_ns"]
        if end<lo or start>hi:continue
        if start>cursor or b["end_ns"]-a["monotonic_ns"]>max_gap_ns:break
        g=v.get("memory_gauges",{})
        p=v.get("psi_total_us_delta",{}).get("memory",{})
        if not g.get("start") or not g.get("end") or not {"some","full"}<=p.keys():break
        covered.append(v);cursor=b["end_ns"]
        if b["monotonic_ns"]>=hi:break
    if not covered or covered[-1]["end_ns"]<hi or b["monotonic_ns"]<hi:return dict(status="unobserved",intervals=covered)
    gauges=[v["memory_gauges"][k] for v in covered for k in ("start","end")]
    return dict(status="bracketed_samples",min_available_bytes=min(g["mem_available_bytes"] for g in gauges),
                max_logical_swap_used_bytes=max(g["swap_used_bytes"] for g in gauges),
                memory_psi_us={k:sum(v["psi_total_us_delta"]["memory"][k] for v in covered) for k in ("some","full")},
                intervals=covered,note="Sampled covariates, not exact operation-level stall or causal evidence.")

def hip_payloads(rows):
    audit=audit_gpu(rows)
    if audit["status"] not in ("payloads_verified","payload_divergence"):
        return dict(status="unqualified",audit=audit)
    if rows[1].get("lane")!="gemm_copy_chain" or rows[1].get("iterations")!=6:
        return dict(status="unqualified",reason="wrong_lane")
    result=[]
    for e in rows:
        if e.get("stage")!="verified":continue
        i=e["operation"];want=sha(expected(i))
        if (e.get("tensor_role")!=ROLES[i] or e.get("expected_sha256")!=want or
            e.get("expected_bytes")!=4096 or e.get("observed_bytes")!=4096):
            return dict(status="unqualified",reason="oracle_or_role_mismatch")
        result.append(dict(operation=i,role=ROLES[i],expected_sha256=want,
                           observed_sha256=e["sha256"],ok=e["sha256"]==want))
    return dict(status="observed_prefix",operations=result,audit=audit)

def raw_payloads(directory):
    """Raw little-endian FP32 results, exported at each named operation.
    Not proof of API route; route provenance belongs to actual producer.
    """
    result=[]
    for i,role in enumerate(ROLES):
        p=directory/f"{i:02d}-{role}.f32"
        if not p.is_file():break
        # Reject unbounded/unexpected files before reading.
        if p.stat().st_size!=4096:return dict(status="unqualified",reason="wrong_payload_size",operation=i)
        observed=p.read_bytes()
        if len(observed)!=4096:return dict(status="unqualified",reason="wrong_payload_size",operation=i)
        want=expected(i)
        # Signed zero is not an arithmetic discrepancy; same policy as HIP.
        values=struct.unpack("<1024f",observed)
        normalized=struct.pack("<1024f",*(0.0 if x==0 else x for x in values))
        result.append(dict(operation=i,role=role,expected_sha256=sha(want),
            observed_sha256=sha(normalized),raw_sha256=sha(observed),ok=normalized==want))
        if normalized!=want:break
    return dict(status="observed_prefix" if result else "unobserved",operations=result)

def compare(hip_rows,vulkan,coupled):
    observations={"hip":hip_payloads(hip_rows),"vulkan":raw_payloads(vulkan),"coupled":raw_payloads(coupled)}
    return dict(observations=observations,
        shared_operations=sorted(set.intersection(*(set(e["operation"] for e in v.get("operations",[])) for v in observations.values()))),
        status="payload_comparison_only",route_attribution="unverified",
        root_cause="unresolved",release_admitted=False,
        note="Raw Vulkan/coupled payloads alone do not establish execution route, matched device, boot or environment.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("hip","vulkan","coupled","output"):
        p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    rows,meta=stream(a.hip)
    report=compare(rows,a.vulkan,a.coupled)
    report["hip_source"]=meta
    if meta["status"]!="read":report["status"]="damaged_hip_source"
    with a.output.open("x") as f:json.dump(report,f,indent=2)

if __name__=="__main__":main()
