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
            r"static int ttm_bo_retirement_check_resv\(struct ttm_buffer_object \*bo\)\n"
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
"""
        suffix = r"""
int main(void) {
    struct dma_fence fs[] = {{1}, {1}, {1}};
    struct dma_resv original = { false, fs, 3 };
    struct ttm_buffer_object bo = { .base = { .resv = &original } };

    assert(ttm_bo_retirement_check_resv(&bo) == 0);
    assert(!original.locked);

    fs[1].status = -EIO;
    assert(ttm_bo_retirement_check_resv(&bo) == -EIO);
    assert(!original.locked);

    fs[1].status = 0;
    assert(ttm_bo_retirement_check_resv(&bo) == -EAGAIN);
    assert(!original.locked);

    fs[1].status = 1;
    original.locked = true;
    assert(ttm_bo_retirement_check_resv(&bo) == -EBUSY);
    assert(original.locked);
    original.locked = false;

    original.count = 0;
    assert(ttm_bo_retirement_check_resv(&bo) == 0);
    assert(!original.locked);

    bo.base.resv = &bo.base._resv;
    assert(ttm_bo_retirement_check_resv(&bo) == 0);
    puts("six isolated native status branches passed");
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
            self.assertIn("six isolated native status branches passed", result.stdout)

    def test_source_release_precedes_copy(self):
        source = PATCH.read_text()
        hunk = source.split("@@ -316,25 +382,34 @@", 1)[1]
        additions = "\n".join(line[1:] for line in hunk.splitlines()
                              if line.startswith("+") and not line.startswith("+++"))
        self.assertLess(additions.index("ttm_bo_retirement_check_resv(bo)"),
                        additions.index("ret = ttm_bo_individualize_resv(bo);"))
        self.assertIn("ttm_bo_defer_retirement_copy(bo, ret);", hunk)
        self.assertIn("dma_resv_for_each_fence(&cursor, original,", source)


if __name__ == "__main__":
    unittest.main()
