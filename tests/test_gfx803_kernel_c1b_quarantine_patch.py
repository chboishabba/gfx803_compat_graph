"""CPU-only source-application checks for the kernel C1b patch.

The test uses the retained full v7.3 source tree when available, but never
loads a module, installs anything, reboots, or touches the GPU.
"""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-kernel-c1b-quarantine-rfc.patch"
SOURCE_ROOT = Path(
    os.environ.get(
        "GFX803_KERNEL_SOURCE_ROOT",
        "/mnt/truenas/comet-net/gfx803_drm_qual_build_54e1c0d3/linux-source",
    )
)
REL = "drivers/gpu/drm/amd/amdgpu/amdgpu_device.c"


class KernelC1bPatchTest(unittest.TestCase):
    def test_patch_applies_to_retained_v73_source_and_gates_resume(self) -> None:
        self.assertTrue(PATCH.is_file(), str(PATCH))
        source = SOURCE_ROOT / REL
        self.assertTrue(source.is_file(), str(source))
        git = shutil.which("git")
        self.assertIsNotNone(git)

        with tempfile.TemporaryDirectory(prefix="gfx803-kernel-c1b-") as root:
            work = Path(root)
            target = work / REL
            target.parent.mkdir(parents=True)
            shutil.copy2(source, target)
            subprocess.run([git, "init", "-q"], cwd=work, check=True)
            subprocess.run([git, "add", REL], cwd=work, check=True)
            subprocess.run(
                [git, "-c", "user.name=test", "-c", "user.email=test@example.invalid",
                 "commit", "-qm", "fixture"],
                cwd=work,
                check=True,
            )
            result = subprocess.run(
                [git, "apply", "--check", str(PATCH)],
                cwd=work,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

            subprocess.run([git, "apply", str(PATCH)], cwd=work, check=True)
            modified = target.read_text()
            self.assertIn("gfx803_quarantined", modified)
            self.assertIn("KFD post-reset failed", modified)
            self.assertIn("if (r)\n\t\tgoto reset_unlock", modified)
            self.assertLess(
                modified.index("amdgpu_device_gpu_resume(adev, &device_list"),
                modified.index("amdgpu_device_sched_resume(&device_list"),
            )


if __name__ == "__main__":
    unittest.main()
