"""CPU-only tests for the GFX8 C1b fail-closed recovery contract."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PATH = Path(__file__).parents[1] / "scripts" / "gfx803_c1b_recovery_contract.py"
SPEC = importlib.util.spec_from_file_location("c1b_contract", PATH)
assert SPEC is not None and SPEC.loader is not None
MOD = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MOD
SPEC.loader.exec_module(MOD)


class C1bRecoveryContractTests(unittest.TestCase):
    def test_success_requires_explicit_scheduler_qualification(self) -> None:
        model = MOD.RecoveryModel()
        model.begin_reset()
        model.post_reset(0)
        self.assertEqual(model.admission, "qualified")
        self.assertFalse(model.schedulers_open)
        self.assertFalse(model.scheduler_admission_allowed())
        model.qualify_schedulers()
        self.assertTrue(model.schedulers_open)
        self.assertTrue(model.scheduler_admission_allowed())
        self.assertFalse(model.kfd_locked)
        self.assertTrue(model.queue_manager_started)

    def test_kfd_resume_failure_quarantines_and_unwinds(self) -> None:
        model = MOD.RecoveryModel()
        model.begin_reset()
        model.post_reset(-110)
        self.assertEqual(model.phase, "quarantined")
        self.assertEqual(model.admission, "quarantined")
        self.assertEqual(model.recovery_errno, -110)
        self.assertFalse(model.kfd_locked)
        self.assertFalse(model.queue_manager_started)
        self.assertFalse(model.schedulers_open)
        self.assertFalse(model.scheduler_admission_allowed())
        self.assertIn("scheduler-admission-denied", model.events)

    def test_cleanup_failure_is_not_promoted(self) -> None:
        model = MOD.RecoveryModel()
        model.begin_reset()
        model.post_reset(0, cleanup_rc=-5)
        self.assertEqual(model.phase, "quarantined")
        self.assertEqual(model.recovery_errno, -5)
        self.assertFalse(model.kfd_locked)
        self.assertFalse(model.queue_manager_started)
        self.assertFalse(model.scheduler_admission_allowed())

    def test_scheduler_cannot_open_before_qualified_recovery(self) -> None:
        model = MOD.RecoveryModel()
        model.begin_reset()
        with self.assertRaises(RuntimeError):
            model.qualify_schedulers()
        model.post_reset(-19)
        with self.assertRaises(RuntimeError):
            model.qualify_schedulers()

    def test_receipt_is_explicitly_non_hardware(self) -> None:
        receipt = MOD.run(-110)
        self.assertFalse(receipt["gpu_executed"])
        self.assertEqual(receipt["mode"], "cpu-only-c1b-recovery-contract")
        self.assertFalse(receipt["scheduler_admission_allowed"])

    def test_cli_failure_injection(self) -> None:
        result = subprocess.run(
            [sys.executable, str(PATH), "--kfd-resume-rc", "-110"],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn('"admission": "quarantined"', result.stdout)
        self.assertIn('"scheduler_admission_allowed": false', result.stdout)

    def test_cli_refuses_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "receipt.json"
            output.write_text("{}")
            result = subprocess.run(
                [
                    sys.executable, str(PATH),
                    "--kfd-resume-rc", "0",
                    "--out", str(output),
                ],
                capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("refuse to overwrite", result.stderr)


if __name__ == "__main__":
    unittest.main()
