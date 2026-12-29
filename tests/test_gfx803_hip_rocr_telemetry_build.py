"""Build-level test for the HIP/ROCr boundary producer."""
from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).parents[1]
SOURCE = ROOT / "runtime/gfx803_hip_rocr_telemetry.c"


class HipRocrTelemetryBuildTests(unittest.TestCase):
    def test_shared_object_exports_boundary_symbols(self) -> None:
        compiler = shutil.which("cc")
        nm = shutil.which("nm")
        if compiler is None or nm is None:
            self.skipTest("C compiler and nm are required")
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "libgfx803_hip_rocr_telemetry.so"
            subprocess.run(
                [compiler, "-shared", "-fPIC", "-O2", "-Wall", "-Wextra",
                 "-o", str(output), str(SOURCE), "-ldl", "-pthread"],
                check=True, timeout=30,
            )
            symbols = subprocess.check_output([nm, "-D", str(output)], text=True)
            for symbol in (
                "hipLaunchKernel", "hipMemcpyAsync", "hipStreamCreate",
                "hipStreamSynchronize", "hipDeviceSynchronize",
                "hsa_queue_create", "hsa_queue_destroy",
            ):
                self.assertRegex(symbols, rf"(?m)^\S+\s+T {symbol}$", msg=symbol)


if __name__ == "__main__":
    unittest.main()
