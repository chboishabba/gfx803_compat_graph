import unittest
from pathlib import Path

PATCH = Path(__file__).resolve().parents[1] / "patches/linux/gfx803-drm-live-pt-containment-candidate.patch"
class LivePTContainment(unittest.TestCase):
    def test_parent_precedes_ttm(self):
        s = PATCH.read_text()
        self.assertIn("+\tbo->parent = amdgpu_bo_ref(parent);", s)
        self.assertIn("bp->resv != parent->tbo.base.resv", s)
        self.assertIn("amdgpu_bo_create_vm_owned(adev, &bp, vmbo, parent)", s)
        self.assertIn("parent = amdgpu_bo_ref(cursor->parent->bo);", s)
        self.assertIn("amdgpu_bo_unref(&parent);", s)
        self.assertNotIn("+\tpt_bo->parent =", s)
    def test_failure_retains_native_tree_and_list(self):
        s = PATCH.read_text()
        self.assertIn("-\tamdgpu_bo_unref(&pt_bo);", s)
        self.assertNotIn("+\tamdgpu_bo_unref(&pt_bo);", s)
        self.assertIn("list_splice_tail_init(&params.tlb_flush_waitlist,", s)
        self.assertIn("&vm->tlb_retained_pt", s)
        self.assertIn("WRITE_ONCE(vm->tlb_retirement_error, r)", s)
        self.assertIn("adev->family == AMDGPU_FAMILY_VI", s)
        self.assertIn("r = -EOPNOTSUPP;", s)

    def test_root_owner_unwind(self):
        s = PATCH.with_name("gfx803-drm-root-init-owner-candidate.patch").read_text()
        self.assertIn("+\troot_bo = &root->bo;", s)
        self.assertIn("+\tamdgpu_vm_bo_base_init(&vm->root, vm, amdgpu_bo_ref(root_bo));", s)
        self.assertEqual(s.count("+\tamdgpu_bo_unreserve(root_bo);"), 2)
        self.assertNotIn("+\tamdgpu_bo_unreserve(vm->root.bo);", s)
