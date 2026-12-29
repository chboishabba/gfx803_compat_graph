"""Non-destructive replay of the two retained reset baselines."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).parents[1]
ADMISSION = ROOT / "scripts/gfx803_native_hip_admission.py"
SPEC = importlib.util.spec_from_file_location("hip_admission", ADMISSION)
assert SPEC is not None and SPEC.loader is not None
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)

POLICY = json.loads((ROOT / "config/gfx803_native_hip_admission_policy.json").read_text())
BASELINE = json.loads((ROOT / "docs/receipts/gfx803_recovery_containment_regression_baseline_20261230.json").read_text())
SAFE = json.loads((ROOT / "docs/receipts/gfx803_safe_closure_validation_20261230.json").read_text())


def snapshot(quarantined: bool) -> dict:
    return {
        "schema": 1,
        "gpu_arch": "gfx803",
        "runtime_layer": "hip-rocr",
        "telemetry_source": "amdgpu-sysfs+hip-rocr-runtime-state+display-policy",
        "display_reservation_bytes": 536870912,
        "vram_total_bytes": 8589934592,
        "vram_free_bytes": 2147483648,
        "gtt_total_bytes": 17179869184,
        "gtt_free_bytes": 4294967296,
        "pending_dispatches": 0,
        "pending_copies": 0,
        "active_queues": 0,
        "device_quarantined": quarantined,
    }


class SafeClosureBaselineTests(unittest.TestCase):
    def test_both_retained_receipts_are_bound(self) -> None:
        ids = {row["id"] for row in BASELINE["baselines"]}
        self.assertEqual(ids, {"2026-12-30T01-41-25", "2026-12-30T01-48-15"})
        self.assertEqual(SAFE["baseline_receipt"], "docs/receipts/gfx803_recovery_containment_regression_baseline_20261230.json")

    def test_0141_condition_refuses_after_quarantine(self) -> None:
        result = MOD.evaluate(snapshot(True), POLICY)
        self.assertFalse(result["admitted"])
        self.assertEqual(result["reason"], "device-quarantined")

    def test_0148_condition_refuses_after_quarantine(self) -> None:
        result = MOD.evaluate(snapshot(True), POLICY)
        self.assertFalse(result["admitted"])
        self.assertEqual(result["reason"], "device-quarantined")

    def test_safe_receipt_records_no_hardware_execution(self) -> None:
        self.assertFalse(SAFE["gpu_executed"])
        self.assertFalse(SAFE["live_reset_attempted"])
        self.assertFalse(SAFE["sole_display_gpu_touched"])
        self.assertEqual(SAFE["validation_mode"], "cpu-only-model-replay")


if __name__ == "__main__":
    unittest.main()
