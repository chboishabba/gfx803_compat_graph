"""Compile and exercise the native TTM last-put error screen, without a GPU.

The tested function is extracted from the ordered qualification patch, not a
second Python implementation. The synthetic reservation mock does not prove
TTM parent ownership, concurrent writer exclusion or physical retirement.
"""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

PATCH = (Path(__file__).resolve().parents[1] / "patches/linux" /
         "gfx803-ttm-retained-copy-discharge-candidate.patch")


class RetainedReservationStatus(unittest.TestCase):
    def test_native_check_extracted_and_executed(self):
        source = PATCH.read_text()
        added = "\n".join(line[1:] for line in source.splitlines()
                          if line.startswith("+") and not line.startswith("+++"))
        match = re.search(
            r"static int ttm_bo_retirement_individualize_resv\(struct ttm_buffer_object \*bo\)\n"
            r"\{.*?^\}", added, re.M | re.S)
        self.assertIsNotNone(match)

        prefix = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <errno.h>
struct dma_fence { int status; };
struct dma_resv {
    bool locked;
    struct dma_fence *fences;
    int count;
};
struct dma_resv_iter { int index; };
struct ttm_buffer_object {
    struct { struct dma_resv *resv, _resv; } base;
};
#define DMA_RESV_USAGE_BOOKKEEP 3
#define dma_resv_for_each_fence(cursor, r, usage, fence) \
    for ((cursor)->index = 0; \
         (cursor)->index < (r)->count && \
         ((fence) = &(r)->fences[(cursor)->index]); \
         (cursor)->index++)
static bool dma_resv_trylock(struct dma_resv *r) {
    if (r->locked) return false;
    r->locked = true;
    return true;
}
static void dma_resv_unlock(struct dma_resv *r) {
    assert(r->locked);
    r->locked = false;
}
static int dma_fence_get_status(struct dma_fence *f) {
    return f->status;
}
static int copy_calls;
static bool copied_with_lock;
static int copy_failure;
static int ttm_bo_individualize_resv(struct ttm_buffer_object *bo) {
    copy_calls++;
    copied_with_lock = bo->base.resv->locked;
    return copy_failure;
}
"""
        suffix = r"""
int main(void) {
    struct dma_fence fs[] = {{1}, {1}, {1}};
    struct dma_resv original = { false, fs, 3 };
    struct ttm_buffer_object bo = { .base = { .resv = &original } };

    assert(ttm_bo_retirement_individualize_resv(&bo) == 0);
    assert(!original.locked);
    assert(copy_calls == 1 && copied_with_lock);

    fs[1].status = -EIO;
    copy_calls = 0;
    assert(ttm_bo_retirement_individualize_resv(&bo) == -EIO);
    assert(!original.locked && copy_calls == 0);

    fs[1].status = 0;
    assert(ttm_bo_retirement_individualize_resv(&bo) == -EAGAIN);
    assert(!original.locked && copy_calls == 0);

    fs[1].status = 1;
    original.locked = true;
    assert(ttm_bo_retirement_individualize_resv(&bo) == -EBUSY);
    assert(original.locked && copy_calls == 0);
    original.locked = false;

    original.count = 0;
    assert(ttm_bo_retirement_individualize_resv(&bo) == 0);
    assert(!original.locked && copy_calls == 1 && copied_with_lock);

    copy_calls = 0;
    copy_failure = -ENOMEM;
    assert(ttm_bo_retirement_individualize_resv(&bo) == -ENOMEM);
    assert(!original.locked && copy_calls == 1 && copied_with_lock);
    copy_failure = 0;
    copy_calls = 0;

    bo.base.resv = &bo.base._resv;
    assert(ttm_bo_retirement_individualize_resv(&bo) == 0);
    assert(copy_calls == 0);
    puts("seven native status and lock-interval branches passed");
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as directory:
            test_src = Path(directory) / "check.c"
            exe = Path(directory) / "check"
            test_src.write_text(prefix + "\n" + match.group(0) + "\n" + suffix)
            subprocess.run(
                ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                 str(test_src), "-o", str(exe)],
                check=True, timeout=30)
            result = subprocess.run([str(exe)], check=True,
                                    text=True, capture_output=True, timeout=30)
            self.assertIn("seven native status and lock-interval branches passed", result.stdout)

    def test_source_release_precedes_copy(self):
        source = PATCH.read_text()
        hunk = source.split("@@ -316,25 +387,29 @@", 1)[1]
        self.assertIn("ttm_bo_retirement_individualize_resv(bo)", hunk)
        self.assertIn("ttm_bo_defer_retirement_copy(bo, ret);", hunk)
        check = source.split("static int ttm_bo_retirement_individualize_resv", 1)[1]
        check = check.split("\n+}", 1)[0]
        self.assertLess(check.index("dma_resv_for_each_fence("),
                        check.index("ttm_bo_individualize_resv(bo)"))
        self.assertLess(check.index("ttm_bo_individualize_resv(bo)"),
                        check.index("dma_resv_unlock(original);"))


if __name__ == "__main__":
    unittest.main()
