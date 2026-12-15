"""Source-only candidate contract. No kernel/GPU execution."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-vi-reset-resume-disposition-candidate.patch"

class ViResetResume(unittest.TestCase):
    def test_order_and_scope(self):
        s = PATCH.read_text()
        added = "\n".join(l[1:] for l in s.splitlines()
                          if l.startswith("+") and not l.startswith("+++"))
        self.assertIn("!amdgpu_sriov_vf(adev)", added)
        self.assertIn("if (vi_pre_error)", added)
        self.assertIn("r = vi_pre_error;", added)
        self.assertIn("else if (r == -EAGAIN)", added)
        self.assertIn("r = amdgpu_vi_reset_resume_status(device_list);\n\tif (r)\n\t\treturn r;", added)
        self.assertIn("!reset_context || reset_context->src", added)
        self.assertIn("r = amdgpu_device_sched_resume(&device_list, NULL, false);\n\tif (!r)\n\t\tr = amdgpu_device_gpu_resume", added)
        self.assertIn("atomic_set(&adev->reset_domain->reset_res, r)", added)
        self.assertNotIn("asic_reset_res = 0", added)
        self.assertNotIn("physical_retirement_certified = true", added)

if __name__ == "__main__":
    unittest.main()
