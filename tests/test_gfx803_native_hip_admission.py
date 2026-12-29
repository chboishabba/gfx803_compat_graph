"""CPU-only tests for native HIP/ROCr admission."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PATH = Path(__file__).parents[1] / "scripts" / "gfx803_native_hip_admission.py"
SPEC = importlib.util.spec_from_file_location("hip_admission", PATH)
assert SPEC is not None and SPEC.loader is not None
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


POLICY = {
    "min_display_reservation_bytes": 256 * 1024 * 1024,
    "min_vram_free_bytes": 1024 * 1024 * 1024,
    "min_gtt_free_bytes": 512 * 1024 * 1024,
    "max_pending_dispatches": 8,
    "max_pending_copies": 4,
    "max_active_queues": 8,
}


def snapshot() -> dict:
    return {
        "schema": 1,
        "gpu_arch": "gfx803",
        "runtime_layer": "hip-rocr",
        "telemetry_source": "observer-v1",
        "display_reservation_bytes": 512 * 1024 * 1024,
        "vram_total_bytes": 8 * 1024 * 1024 * 1024,
        "vram_free_bytes": 2 * 1024 * 1024 * 1024,
        "gtt_total_bytes": 16 * 1024 * 1024 * 1024,
        "gtt_free_bytes": 4 * 1024 * 1024 * 1024,
        "pending_dispatches": 1,
        "pending_copies": 0,
        "active_queues": 1,
        "device_quarantined": False,
    }


class NativeHipAdmissionTests(unittest.TestCase):
    def test_healthy_snapshot_is_admitted(self) -> None:
        result = MOD.evaluate(snapshot(), POLICY)
        self.assertTrue(result["admitted"])
        self.assertFalse(result["gpu_executed"])

    def test_display_reservation_is_enforced(self) -> None:
        current = snapshot()
        current["display_reservation_bytes"] = 1
        result = MOD.evaluate(current, POLICY)
        self.assertFalse(result["admitted"])
        self.assertEqual(result["reason"], "display-reservation-below-policy")

    def test_queue_depth_is_enforced(self) -> None:
        current = snapshot()
        current["pending_dispatches"] = 9
        result = MOD.evaluate(current, POLICY)
        self.assertFalse(result["admitted"])
        self.assertEqual(result["reason"], "dispatch-depth-beyond-policy")

    def test_copy_depth_is_enforced(self) -> None:
        current = snapshot()
        current["pending_copies"] = 5
        result = MOD.evaluate(current, POLICY)
        self.assertFalse(result["admitted"])
        self.assertEqual(result["reason"], "copy-depth-beyond-policy")

    def test_active_queue_count_is_enforced(self) -> None:
        current = snapshot()
        current["active_queues"] = 9
        result = MOD.evaluate(current, POLICY)
        self.assertFalse(result["admitted"])
        self.assertEqual(result["reason"], "queue-count-beyond-policy")

    def test_quarantined_device_is_denied(self) -> None:
        current = snapshot()
        current["device_quarantined"] = True
        result = MOD.evaluate(current, POLICY)
        self.assertFalse(result["admitted"])
        self.assertEqual(result["reason"], "device-quarantined")

    def test_wrong_layer_is_denied(self) -> None:
        current = snapshot()
        current["runtime_layer"] = "python-pytorch"
        result = MOD.evaluate(current, POLICY)
        self.assertFalse(result["admitted"])

    def test_missing_snapshot_fields_fail_closed(self) -> None:
        with self.assertRaises(ValueError):
            MOD.evaluate({"schema": 1}, POLICY)

    def test_cli_denial_has_nonzero_status(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            snap = root / "snapshot.json"
            policy = root / "policy.json"
            snap.write_text('{"schema": 1, "gpu_arch": "gfx803"}')
            policy.write_text("{}")
            result = subprocess.run(
                [
                    sys.executable, str(PATH),
                    "--snapshot", str(snap),
                    "--policy", str(policy),
                ],
                capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("missing required fields", result.stderr)


if __name__ == "__main__":
    unittest.main()
