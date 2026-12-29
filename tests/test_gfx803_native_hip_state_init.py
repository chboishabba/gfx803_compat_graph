"""CPU-only tests for per-process telemetry-state initialization."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import tempfile
import unittest


PATH = Path(__file__).parents[1] / "scripts" / "gfx803_native_hip_state_init.py"
SPEC = importlib.util.spec_from_file_location("hip_state_init", PATH)
assert SPEC is not None and SPEC.loader is not None
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class NativeHipStateInitTests(unittest.TestCase):
    def make_sysfs(self, root: Path) -> tuple[Path, Path]:
        dev = root / "bus/pci/devices/0000:03:00.0"
        dev.mkdir(parents=True)
        for name, value in {
            "vendor": "0x1002\n", "device": "0x67df\n", "class": "0x030000\n",
        }.items():
            (dev / name).write_text(value)
        driver = root / "drivers/amdgpu"
        driver.mkdir(parents=True)
        (dev / "driver").symlink_to(driver)
        quarantine = root / "quarantine"
        quarantine.write_text("0\n")
        return root, quarantine

    def test_initializes_zero_counters_from_kernel_quarantine(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sysfs, quarantine = self.make_sysfs(root)
            state = root / "session.json"
            result = MOD.initialize(state, sysfs, quarantine)
            self.assertEqual(result["device_bdf"], "0000:03:00.0")
            self.assertEqual(result["pending_dispatches"], 0)
            self.assertEqual(result["pending_copies"], 0)
            self.assertFalse(result["device_quarantined"])
            self.assertTrue(state.is_file())

    def test_missing_kernel_quarantine_refuses_session(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sysfs, _ = self.make_sysfs(root)
            with self.assertRaises(ValueError):
                MOD.initialize(root / "session.json", sysfs, root / "missing")

    def test_existing_session_cannot_be_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sysfs, quarantine = self.make_sysfs(root)
            state = root / "session.json"
            state.write_text("existing\n")
            with self.assertRaises(ValueError):
                MOD.initialize(state, sysfs, quarantine)


if __name__ == "__main__":
    unittest.main()
