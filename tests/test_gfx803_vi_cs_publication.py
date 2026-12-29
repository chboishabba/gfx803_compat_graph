"""Source-order controls for VI's native DRM CS submit-to-publish seal.

The candidate is a source patch, not runtime confirmation of native lock
ordering, KFD/firmware exclusion, or actual physical retirement.
"""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-vi-cs-publication-seal-candidate.patch"
MANIFEST = ROOT / "patches/gfx803-native-rfc-series.json"


class ViCsPublicationSealTest(unittest.TestCase):
    def test_patch_joins_existing_vm_reader(self):
        s = PATCH.read_text()
        self.assertEqual(s.count("diff --git "), 1)
        self.assertIn("amdgpu_vm_retirement_enter(p->adev, vm)", s)
        self.assertIn("amdgpu_vm_retirement_exit(p->adev, vm)", s)
        self.assertIn("p->fence = dma_fence_get(", s)
        self.assertIn("amdgpu_vm_move_to_lru_tail(p->adev", s)
        self.assertIn("mutex_unlock(&p->adev->notifier_lock);", s)
        self.assertIn("+\t\treturn r;", s)
        self.assertEqual(s.count("+\tamdgpu_vm_retirement_exit(p->adev, vm);"), 1)
        self.assertEqual(s.count("+\tr = amdgpu_vm_retirement_enter(p->adev, vm);"), 1)

    def test_right_side_order_and_manifest_dependency(self):
        s = PATCH.read_text()
        added = "\n".join(line[1:] for line in s.splitlines()
                          if line.startswith("+") and not line.startswith("+++"))
        self.assertLess(added.index("amdgpu_vm_retirement_enter(p->adev, vm)"),
                        added.index("amdgpu_vm_retirement_exit(p->adev, vm)"))
        final_hunk = s.split("@@ -1380,8 +1390,10 @@", 1)[1]
        self.assertLess(final_hunk.index("+\\tamdgpu_vm_retirement_exit(p->adev, vm);"),
                        final_hunk.index(" \\tmutex_unlock(&p->adev->notifier_lock);"))
        names = json.loads(MANIFEST.read_text())["linux"]["drm_qualification_patches"]
        self.assertLess(names.index("gfx803-drm-vm-observation-candidate.patch"),
                        names.index(PATCH.name))
        self.assertLess(names.index("gfx803-vi-vm-publication-seal-candidate.patch"),
                        names.index(PATCH.name))
        self.assertIn(PATCH.name, names)
        self.assertLess(names.index(PATCH.name),
                        names.index("gfx803-vi-kfd-userptr-cs-refusal-candidate.patch"))


if __name__ == "__main__":
    unittest.main()
