"""Static source controls, not native compilation or lifetime proof."""
import unittest
from pathlib import Path
PATCH = Path(__file__).resolve().parents[1] / "patches/linux/gfx803-ttm-owned-reservation-copy-containment-candidate.patch"
class OwnedReservationCopy(unittest.TestCase):
    def test_deferred_before_callback(self):
        s = PATCH.read_text()
        a = s.index("+\t\tif (ret && bo->retirement_parent_owned)")
        b = s.index("+\t\t\tttm_bo_defer_retirement_copy(bo);", a)
        c = s.index("+\t\t\treturn;", b)
        self.assertLess(a, b)
        self.assertLess(b, c)
    def test_worker_consumes_original(self):
        s = PATCH.read_text()
        a = s.index("struct dma_resv *original = bo->base.resv")
        b = s.index("dma_resv_lock(original, NULL)", a)
        c = s.index("dma_resv_wait_timeout(original", b)
        d = s.index("ret = ttm_bo_individualize_resv(bo);", c)
        e = s.index("dma_resv_unlock(original);", d)
        f = s.index("ttm_bo_put(bo);", e)
        self.assertEqual(sorted([a,b,c,d,e,f]), [a,b,c,d,e,f])
        self.assertIn("if (waited <= 0)", s)
        self.assertIn("WRITE_ONCE(bo->retirement_copy_error, ret)", s)
    def test_only_explicit_parent_optin(self):
        s = PATCH.read_text()
        self.assertIn("if (parent)", s)
        self.assertIn("ttm_bo_init_reserved_owned", s)
        self.assertIn("alignment, ctx, sg, resv, destroy, false", s)
        self.assertIn("fbo->base.retirement_parent_owned = false", s)
        self.assertIn("READ_ONCE(bo->retirement_copy_pending)", s)
