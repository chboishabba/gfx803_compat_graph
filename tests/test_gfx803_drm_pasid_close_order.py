"""Static source ordering controls for the independent candidate, not a kernel test."""
import unittest
from pathlib import Path
PATCH=Path(__file__).resolve().parents[1]/"patches/linux/gfx803-drm-pasid-close-order-candidate.patch"
class PasidCloseOrder(unittest.TestCase):
    def test_added_order(self):
        s=PATCH.read_text()
        plus="\n".join(x[1:] for x in s.splitlines() if x.startswith("+") and not x.startswith("+++"))
        for p in ("error_pd","pd"):
            target="amdgpu_pasid_free_delayed("+p+"->tbo.base.resv, pasid);"
            i=plus.index(target)
            a=plus.rfind("amdgpu_pasid_clear_owner(pasid);",0,i)
            b=plus.rfind("amdgpu_vm_fini(adev, &fpriv->vm);",0,i)
            c=plus.index("amdgpu_bo_unref(&"+p+");",i)
            self.assertTrue(0<=a<b<i<c)
        self.assertIn("drm_exec_fini(&exec);",plus)
        self.assertNotIn("dma_fence_wait(",plus)
