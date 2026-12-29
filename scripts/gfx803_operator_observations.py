#!/usr/bin/env python3
"""Typed, non-promotional joins of already retained application observations.

Original CTest/OpInfo denominators are never changed by these reports.
The inputs are operator summaries, not independently reopened GPU artifacts.
HIP, RADV and post-fault scopes retain their distinct identities.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import re

HEX64 = re.compile(r"[0-9a-f]{64}")
HEX40 = re.compile(r"[0-9a-f]{40}")
STORE = re.compile(r"/nix/store/[0-9a-z]{32}-[A-Za-z0-9+._?=-]+")
BOOT = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def matches(pattern, x):
    return isinstance(x, str) and pattern.fullmatch(x) is not None


def positive(x):
    return type(x) in (int, float) and math.isfinite(x) and x > 0


def counts(x):
    return type(x) is int and x >= 0


def topk(d):
    q, w = d["qualified_cases"], d["withheld_cases"]
    require(isinstance(q, list) and isinstance(w, list) and q and
            all(type(i) is int for i in q + w) and sorted(q + w) == list(range(9)),
            "invalid nine-case partition")
    require(d["values_ok"] is True and d["indices_ok"] is True and
            d["arch"] == "gfx803" and d["complete_schaka_benchmark"] is False and
            d["release_admitted"] is False and d["physical_retirement_certified"] is False,
            "unexpected qualification scope or promotion")
    require(matches(HEX40, d["review_head"]) and matches(BOOT, d["qualification_boot"]) and
            matches(STORE, d["overlay"]) and matches(STORE, d["wheel_store"]) and
            all(matches(HEX64, d[key]) for key in
                ("wheel_sha256", "hip_member_sha256", "build_receipt_sha256")),
            "reviewed binary identity missing")
    rows = d["cases"]
    require(isinstance(rows, list) and len(rows) == 9 and
            all(type(x["case"]) is int for x in rows) and
            sorted(x["case"] for x in rows) == list(range(9)), "incomplete case inventory")
    for row in rows:
        if row["case"] in q:
            require(row["reviewed_status"] == "ok" and positive(row["reviewed_median_ms"]),
                    "qualified case missing measured result")
        else:
            require(row["reviewed_status"] == "withheld" and row["reviewed_median_ms"] is None,
                    "withheld case misclassified")
    return {
        "layer": "pytorch-opinfo", "backend": "HIP/PyTorch",
        "scope": "separate TopK benchmark, not original OpInfo node replay",
        "identity": [d["review_head"], d["wheel_sha256"], d["qualification_boot"]],
        "overlay": d["overlay"], "wheel_sha256": d["wheel_sha256"],
        "reviewed_artifact": reviewed_artifact(d),
        "case_signatures": {str(x["case"]): [x["shape"], x["k"], x["dtype"]] for x in rows},
        "warmups": d["warmups"], "reference": "same-dtype-multiset",
        "qualified_cases": sorted(q), "withheld_cases": sorted(w),
        "medians_ms": {str(x["case"]): x["reviewed_median_ms"] for x in rows if x["case"] in q},
        "cache_publication_reported": d["cache_published"] is True,
        "clean_client_restore_verified": d["clean_client_restore_verified"] is True,
        "complete_schaka_benchmark": False,
    }


def topk_followup(d):
    q = d['qualified_cases']
    require(q == [0, 1, 4, 5] and all(type(i) is int for i in q) and
            d['execution_order'] == [0, 1, 5, 4], 'unexpected follow-up case inventory')
    require(d['arch'] == 'gfx803' and d['warmups'] == 5 and d['timed_iterations'] == 50 and
            d['reference'] == 'ordered CPU FP32-widened topk with gathered values and distinct indices' and
            all(type(d[k]) is int and d[k] == 0 for k in ('prep_rc', 'exec_rc', 'export_rc', 'done')),
            'follow-up execution or protocol mismatch')
    require(all(d[k] is False for k in ('complete_schaka_benchmark', 'matched_nine_case_ab',
                'physical_retirement_certified', 'release_admitted')) and
            d['maintainer_acceptance'] == 'pending', 'unexpected follow-up promotion')
    require(all(matches(HEX40, d[k]) for k in ('review_head', 'qualification_source_head', 'lease_owner_head')) and
            all(matches(HEX64, d[k]) for k in ('wheel_sha256', 'hip_member_sha256', 'build_receipt_sha256')) and
            all(matches(STORE, d[k]) for k in ('overlay', 'wheel_store')), 'follow-up identity missing')
    rows = d['cases']
    require(isinstance(rows, list) and all(type(x['case']) is int for x in rows) and
            sorted(x['case'] for x in rows) == q, 'duplicate or missing follow-up result')
    for x in rows:
        require(x['status'] == 'ok' and x['values_ok'] is True and x['indices_ok'] is True and
                positive(x['median_ms']) and positive(x['min_ms']) and x['min_ms'] <= x['median_ms'],
                'follow-up result not qualified')
    for name in ('patched-followup.csv', 'run/observed.csv'):
        require(matches(HEX64, d['artifacts'][name]['sha256']) and
                d['artifacts'][name]['reconstructed_hash_match'] is True, 'CSV hash report missing')
    for name in ('run/accepted.json', 'plan.json'):
        require(matches(HEX64, d['artifacts'][name]['sha256']) and
                d['artifacts'][name]['raw_retrieved'] is False, 'raw receipt scope mismatch')
    return {
        'layer': 'pytorch-opinfo', 'backend': 'HIP/PyTorch',
        'scope': 'four-case reviewed TopK follow-up, not original OpInfo replay',
        'identity': [d['review_head'], d['wheel_sha256'], d['artifacts']['run/accepted.json']['sha256']],
        'reviewed_artifact': reviewed_artifact(d), 'qualified_cases': q,
        'medians_ms': {str(x['case']): x['median_ms'] for x in rows},
        'case_signatures': {str(x['case']): [x['shape'], x['k'], x['dtype']] for x in rows},
        'warmups': 5, 'timed_iterations': 50, 'reference': d['reference'],
        'complete_schaka_benchmark': False, 'matched_nine_case_ab': False,
        'physical_retirement_certified': False, 'raw_plan_and_acceptance_retrieved': False,
    }


def reviewed_artifact(d):
    return [d[k] for k in ('review_head', 'wheel_store', 'overlay', 'wheel_sha256',
                            'hip_member_sha256', 'build_receipt_sha256', 'torch', 'hip', 'arch')]


def join_reviewed_topk(rows):
    publications = [r for r in rows if r['schema'] == 'gfx803.topk-reviewed-publication.operator.v1']
    for followup in (r for r in rows if r['schema'] == 'gfx803.topk-reviewed-followup.operator.v1'):
        matches_prior = [r for r in publications if r['reviewed_artifact'] == followup['reviewed_artifact']]
        require(len(matches_prior) <= 1, 'ambiguous reviewed publication identity')
        if not matches_prior:
            continue
        prior = matches_prior[0]
        require(prior['withheld_cases'] == followup['qualified_cases'] and
                set(prior['qualified_cases']).isdisjoint(followup['qualified_cases']),
                'follow-up does not close the original withheld partition')
        require(all(prior['case_signatures'][k] == v for k, v in followup['case_signatures'].items()),
                'follow-up case signature differs from publication inventory')
        followup['combined_reported_case_ids'] = sorted(prior['qualified_cases'] + followup['qualified_cases'])
        followup['prior_publication_receipt_sha256'] = prior['receipt_sha256']
        followup['combined_campaign_protocols'] = [
            {'warmups': prior['warmups'], 'reference': prior['reference']},
            {'warmups': followup['warmups'], 'reference': followup['reference']},
        ]


def radv(d):
    e, c, g = d["execution"], d["campaign"], d["post_generation"]
    require(d["physical_retirement_certified"] is False and
            d["whole_stack_release_admitted"] is False and
            d["original_lila_900_token_contract_accepted"] is False,
            "unexpected Vulkan promotion")
    require(matches(STORE, e["closure"]) and
            all(matches(HEX40, e[k]) for k in ("gfx803", "lila", "core")) and
            matches(BOOT, e["boot_id_reported_in_predecessor"]) and
            matches(HEX64, c["checkpoint_sha256"]), "Vulkan source/runtime identity missing")
    require(c["exit"] == 0 and c["native_device_execution"] is True and
            c["full_table_parity"] is True and
            all(counts(c[k]) for k in ("prior_windows", "new_windows", "windows", "total_train_windows", "tokens")) and
            c["new_windows"] > 0 and c["prior_windows"] + c["new_windows"] == c["windows"] == c["total_train_windows"] and
            c["stop_reason"] == "source_prefix_limit" and c["duration_completed"] is False,
            "expected source-complete (not duration-complete) campaign")
    require(all(positive(c[k]) for k in ("active_seconds", "active_transitions_per_second",
                                       "end_to_end_transitions_per_second")) and
            g["exit"] == 0 and g["output_parity"] is True and g["history_parity"] is True and
            type(g["generated_tokens"]) is int and g["generated_tokens"] == len(g["generated"]) and
            type(g["invalid_readout_stop"]) is bool,
            "missing native measurement or generation parity")
    return {
        "layer": "composed-workloads", "backend": "Vulkan/RADV (not HIP)",
        "scope": "packed LILA acquisition and generation; no ROCm API coverage",
        "identity": [e["core"], e["lila"], e["closure"], c["checkpoint_sha256"]],
        "closure": e["closure"], "mesa": e["mesa"], "llvm": e["llvm"],
        "windows": c["windows"], "new_windows": c["new_windows"], "tokens": c["tokens"],
        "active_seconds": c["active_seconds"],
        "active_transitions_per_second": c["active_transitions_per_second"],
        "end_to_end_transitions_per_second": c["end_to_end_transitions_per_second"],
        "duration_completed": False, "stop_reason": c["stop_reason"],
        "generated_tokens": g["generated_tokens"],
        "invalid_readout_stop": g["invalid_readout_stop"],
        "kernel_gpu_faults_reported": e["kernel_gpu_faults_reported"],
        "desktop_active_reported": e["desktop_active_reported"],
        "original_lila_900_token_contract_accepted": False,
    }


def postfault(d):
    require(d["status"] == "empirical-pass" and d["execute_exit"] == 0 and
            d["fresh_compute_demonstrated"] is True and d["gpu_executed"] is True and
            d["normal_lease_admitted"] is False and d["physical_retirement_certified"] is False and
            d["original_blocked_lease_preserved"] is True and d["one_shot_consumed"] is True and
            d["journal_complete"] is True and d["new_fault_lines"] == [] and
            d["values_ok"] is True and d["indices_ok"] is True,
            "postfault receipt cannot establish scoped empirical continuity")
    require(matches(BOOT, d["boot_id"]) and matches(HEX40, d["execution_head"]) and
            matches(HEX64, d["candidate_plan_sha256"]), "postfault identity missing")
    return {
        "layer": "rocr-hsa-kfd", "backend": "HIP/PyTorch",
        "scope": "one empirical same-boot fresh-process probe, not physical recovery or admission",
        "identity": [d["boot_id"], d["prior_fault_pid"], d["candidate_plan_sha256"]],
        "boot_id": d["boot_id"], "prior_fault_pid": d["prior_fault_pid"],
        "case": d["case"], "topk_calls": d["topk_calls"],
        "fresh_compute_demonstrated": True,
        "normal_lease_admitted": False, "physical_retirement_certified": False,
    }


READERS = {
    "gfx803.topk-reviewed-publication.operator.v1": topk,
    "gfx803.topk-reviewed-followup.operator.v1": topk_followup,
    "x369.nix-radv.full-source-campaign.operator.v1": radv,
    "gfx803.topk-postfault-experiment-operator.v1": postfault,
}


def observations(paths):
    seen = set()
    result = []
    for path in paths:
        raw = Path(path).read_bytes()
        d = json.loads(raw)
        schema = d["schema"]
        require(schema in READERS and isinstance(d["evidence_class"], str) and
                d["evidence_class"].lower().startswith("operator"),
                "unrecognized operator observation schema or evidence class")
        row = READERS[schema](d)
        identity = (schema, *row["identity"])
        require(identity not in seen, "duplicate workload observation identity")
        seen.add(identity)
        row.update(schema=schema, evidence_class=d["evidence_class"],
                   receipt_sha256=hashlib.sha256(raw).hexdigest(),
                   original_artifacts_independently_verified=False,
                   adds_original_ctest_or_opinfo_passes=False,
                   release_admitted=False)
        result.append(row)
    join_reviewed_topk(result)
    return result
