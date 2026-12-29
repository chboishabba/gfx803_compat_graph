#!/usr/bin/env python3
"""Fail-closed native HIP/ROCr admission contract for gfx803.

The gate consumes an observer-produced JSON snapshot and makes no HIP, KFD,
reset, or GPU call. It is intended to be called by a native launcher before
dispatch. It does not claim to instrument an already-running process.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


REQUIRED_FIELDS = (
    "schema",
    "gpu_arch",
    "runtime_layer",
    "telemetry_source",
    "display_reservation_bytes",
    "vram_total_bytes",
    "vram_free_bytes",
    "gtt_total_bytes",
    "gtt_free_bytes",
    "pending_dispatches",
    "pending_copies",
    "active_queues",
)


def _integer(snapshot: dict, name: str) -> int:
    value = snapshot.get(name)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a nonnegative integer")
    return value


def evaluate(snapshot: dict, policy: dict) -> dict:
    if not isinstance(snapshot, dict):
        raise ValueError("snapshot must be a JSON object")
    missing = [name for name in REQUIRED_FIELDS if name not in snapshot]
    if missing:
        raise ValueError("snapshot missing required fields: " + ", ".join(missing))
    if snapshot.get("schema") != 1:
        raise ValueError("unsupported telemetry schema")
    if snapshot.get("gpu_arch") != "gfx803":
        return deny("wrong-gpu-architecture")
    if snapshot.get("runtime_layer") != "hip-rocr":
        return deny("native HIP/ROCr layer not attested")
    if not isinstance(snapshot.get("telemetry_source"), str) or not snapshot["telemetry_source"]:
        return deny("telemetry source missing")
    if snapshot["telemetry_source"] == "unverified":
        return deny("telemetry source unverified")

    display_reservation = _integer(snapshot, "display_reservation_bytes")
    vram_total = _integer(snapshot, "vram_total_bytes")
    vram_free = _integer(snapshot, "vram_free_bytes")
    gtt_total = _integer(snapshot, "gtt_total_bytes")
    gtt_free = _integer(snapshot, "gtt_free_bytes")
    pending_dispatches = _integer(snapshot, "pending_dispatches")
    pending_copies = _integer(snapshot, "pending_copies")
    active_queues = _integer(snapshot, "active_queues")
    if vram_free > vram_total or gtt_free > gtt_total:
        return deny("memory-free-exceeds-total")
    if display_reservation < _policy_int(policy, "min_display_reservation_bytes"):
        return deny("display-reservation-below-policy")
    if vram_free < _policy_int(policy, "min_vram_free_bytes"):
        return deny("vram-headroom-below-policy")
    if gtt_free < _policy_int(policy, "min_gtt_free_bytes"):
        return deny("gtt-headroom-below-policy")
    if pending_dispatches > _policy_int(policy, "max_pending_dispatches"):
        return deny("dispatch-depth-beyond-policy")
    if pending_copies > _policy_int(policy, "max_pending_copies"):
        return deny("copy-depth-beyond-policy")
    if active_queues > _policy_int(policy, "max_active_queues"):
        return deny("queue-count-beyond-policy")
    if bool(snapshot.get("device_quarantined")):
        return deny("device-quarantined")
    return {
        "schema": 1,
        "mode": "native-hip-rocr-pre-dispatch-admission",
        "admitted": True,
        "reason": "all-policy-checks-passed",
        "gpu_executed": False,
        "claim_boundary": [
            "This is a pre-dispatch admission decision, not an in-flight queue monitor.",
            "It does not prove a dispatch will complete or prevent an initial ring fault.",
            "A native launcher must call this gate before dispatch for it to have effect.",
        ],
    }


def _policy_int(policy: dict, name: str) -> int:
    value = policy.get(name)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"policy {name} must be a nonnegative integer")
    return value


def deny(reason: str) -> dict:
    return {
        "schema": 1,
        "mode": "native-hip-rocr-pre-dispatch-admission",
        "admitted": False,
        "reason": reason,
        "gpu_executed": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    try:
        snapshot = json.loads(args.snapshot.read_text())
        policy = json.loads(args.policy.read_text())
        result = evaluate(snapshot, policy)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        parser.error(str(exc))
    if args.out is not None:
        if args.out.exists():
            parser.error("refuse to overwrite existing admission receipt")
        args.out.parent.mkdir(parents=True, exist_ok=True)
        tmp = args.out.with_suffix(args.out.suffix + ".partial")
        tmp.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        tmp.replace(args.out)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["admitted"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
