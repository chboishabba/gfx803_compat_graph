"""CPU-only tests for the real sysfs/runtime-state observer."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


PATH = Path(__file__).parents[1] / "scripts" / "gfx803_native_hip_observe.py"
SPEC = importlib.util.spec_from_file_location("hip_observe", PATH)
assert SPEC is not None and SPEC.loader is not None
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class NativeHipObserveTests(unittest.TestCase):
    def make_sysfs(self, root: Path) -> Path:
        dev = root / "bus/pci/devices/0000:03:00.0"
        dev.mkdir(parents=True)
        values = {
            "vendor": "0x1002\n", "device": "0x67df\n", "class": "0x030000\n",
            "mem_info_vram_total": "8589934592\n",
            "mem_info_vram_used": "1073741824\n",
            "mem_info_gtt_total": "17179869184\n",
            "mem_info_gtt_used": "2147483648\n",
        }
        for name, value in values.items():
            (dev / name).write_text(value)
        driver = root / "drivers/amdgpu"
        driver.mkdir(parents=True)
        (dev / "driver").symlink_to(driver)
        return root

    def test_collects_sysfs_and_runtime_state(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sysfs = self.make_sysfs(root)
            state = root / "telemetry.json"
            state.write_text(json.dumps({
                "pending_dispatches": 1,
                "pending_copies": 0,
                "active_queues": 1,
                "device_quarantined": False,
            }))
            result = MOD.collect(None, state, 536870912, sysfs)
            self.assertEqual(result["gpu_arch"], "gfx803")
            self.assertEqual(result["vram_free_bytes"], 7516192768)
            self.assertEqual(result["gtt_free_bytes"], 15032385536)
            self.assertEqual(result["pending_dispatches"], 1)
            self.assertFalse(result["device_quarantined"])
            self.assertIn("amdgpu-sysfs", result["telemetry_source"])

    def test_missing_runtime_state_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sysfs = self.make_sysfs(root)
            with self.assertRaises(ValueError):
                MOD.collect(None, root / "missing.json", 536870912, sysfs)

    def test_quarantine_is_taken_from_runtime_state(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sysfs = self.make_sysfs(root)
            state = root / "telemetry.json"
            state.write_text(json.dumps({
                "pending_dispatches": 0,
                "pending_copies": 0,
                "active_queues": 0,
                "device_quarantined": True,
            }))
            result = MOD.collect(None, state, 536870912, sysfs)
            self.assertTrue(result["device_quarantined"])


if __name__ == "__main__":
    unittest.main()
