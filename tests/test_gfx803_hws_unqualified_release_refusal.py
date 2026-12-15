"""Qualification-only source guards, not proof of native cessation."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-hws-unqualified-release-refusal-candidate.patch"

class HwsUnqualifiedReleaseTest(unittest.TestCase):
    def test_guards(self):
        added = "\n".join(row[1:] for row in PATCH.read_text().splitlines()
                          if row.startswith("+") and not row.startswith("+++"))
        self.assertEqual(added.count("if (adev->family == AMDGPU_FAMILY_VI)\n\t\treturn -EOPNOTSUPP;"), 2)
        self.assertIn("if (amdgpu_amdkfd_gpuvm_has_physical_pin(mem))\n\t\treturn -EOPNOTSUPP;", added)
        self.assertIn("if (physical || hws_scope)", added)
        self.assertIn("if (gtt->physical_pin)\n\t\treturn -EOPNOTSUPP;", added)
        self.assertNotIn("amdgpu_hmm_pin_release_retired(", added)
        self.assertNotIn("ttm_bo_unpin(", added)
        self.assertNotIn("dma_unmap_sgtable(", added)

if __name__ == "__main__":
    unittest.main()
