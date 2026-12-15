#!/usr/bin/env python3
"""Read-only LILA parent environment preflight; no HIP/Vulkan imports or lease changes."""
import argparse
import hashlib
import json
import os
from pathlib import Path

KEYS = (
    "HSA_OVERRIDE_GFX_VERSION", "ROC_ENABLE_PRE_VEGA",
    "HIP_VISIBLE_DEVICES", "ROCR_VISIBLE_DEVICES", "CUDA_VISIBLE_DEVICES",
    "HIP_LAUNCH_BLOCKING", "HSA_ENABLE_SDMA", "HSA_ENABLE_INTERRUPT",
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(root, environ, kernel):
    plan = json.loads((root / "plan.json").read_bytes())
    if plan["schema"] != "x369.step8-persistent-plan.v1":
        raise ValueError("persistent plan required")
    spec = root / "uninterrupted.json"
    if digest(spec) != plan["specs"]["uninterrupted"]:
        raise ValueError("prepared spec digest mismatch")
    link = json.loads(spec.read_bytes())["continuation"]
    registration = Path(link["run"]) / "registration.json"
    if digest(registration) != link["registration_sha256"]:
        raise ValueError("parent registration digest mismatch")
    expected = json.loads(registration.read_bytes())["runtime"]["startup_runtime"]
    if set(expected["env"]) != set(KEYS):
        raise ValueError("unexpected registered runtime environment inventory")
    mismatches = {key: {"expected": expected["env"][key], "actual": environ.get(key)}
                  for key in KEYS if expected["env"][key] != environ.get(key)}
    if expected["kernel"] != kernel:
        mismatches["kernel"] = {"expected": expected["kernel"], "actual": kernel}
    return {"passed": not mismatches, "mismatches": mismatches,
            "plan_sha256": digest(root / "plan.json"),
            "parent_registration_sha256": digest(registration),
            "scope": "environment and kernel only; no runtime initialization or admission",
            "gpu_executed": False, "lease_modified": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    result = check(args.output.resolve(strict=True), os.environ, os.uname().release)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
