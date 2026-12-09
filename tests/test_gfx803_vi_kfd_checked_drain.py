"""CPU-only native VI userptr CS/PTE/TLB drain source qualification.

Compile the exact patch-owned fence-snapshot method with synthetic reservation
and fence objects. This proves error handling/ownership branches, NOT DMA/GPU
completion, page-table correctness or safe backing release.
"""
from pathlib import Path
import json
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-vi-kfd-checked-cs-pte-drain-candidate.patch"
SERIES = ROOT / "patches/gfx803-native-rfc-series.json"


class ViKfdCheckedDrain(unittest.TestCase):
    def test_bounded_native_locked_fence_snapshot(self):
        source = PATCH.read_text()
        added = "\n".join(line[1:] for line in source.splitlines()
                          if line.startswith("+") and not line.startswith("+++"))
        method = re.search(
            r"static int vi_kfd_wait_published_cs\(struct amdgpu_vm \*vm,\n"
            r".*?\)\n\{[\s\S]*?^\}", added, re.M)
        self.assertIsNotNone(method)
        header = r"""
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <limits.h>
#include <stdio.h>
#define ARRAY_SIZE(x) (sizeof(x) / sizeof((x)[0]))
#define DMA_RESV_USAGE_BOOKKEEP 3
static unsigned long clock_now, clock_step, clock_reads;
static long last_timeout;
static unsigned long read_clock(void) {
    unsigned long now = clock_now;
    clock_now += clock_step;
    ++clock_reads;
    return now;
}
#define jiffies read_clock()
#define time_after_eq(a,b) ((long)((a)-(b)) >= 0)
struct dma_fence { int status, refs; bool kfd; };
struct dma_resv { bool locked; unsigned int count; struct dma_fence *items; };
struct dma_resv_iter { unsigned int index; };
struct ttm_buffer_object { struct { struct dma_resv *resv; } base; };
struct amdgpu_bo { struct ttm_buffer_object tbo; };
struct amdgpu_vm { struct { struct amdgpu_bo *bo; } root; };
#define dma_resv_for_each_fence(cursor,resv,usage,f) \
    for ((cursor)->index = 0; \
         (cursor)->index < (resv)->count && \
         ((f) = &(resv)->items[(cursor)->index]); \
         ++(cursor)->index)
static bool dma_resv_trylock(struct dma_resv *r) {
    if (r->locked) return false;
    r->locked = true;
    return true;
}
static void dma_resv_unlock(struct dma_resv *r) {
    assert(r->locked);
    r->locked = false;
}
static void *to_amdgpu_amdkfd_fence(struct dma_fence *f) {
    return f->kfd ? f : NULL;
}
static struct dma_fence *dma_fence_get(struct dma_fence *f) {
    ++f->refs;
    return f;
}
static void dma_fence_put(struct dma_fence *f) {
    assert(f->refs > 0);
    --f->refs;
}
static long dma_fence_wait_timeout(struct dma_fence *f, bool intr,
                                   long deadline) {
    (void)intr;
    assert(deadline > 0);
    last_timeout = deadline;
    return f->status == 0 ? 0 : 1;
}
static int dma_fence_get_status(struct dma_fence *f) {
    return f->status;
}
"""
        tail = r"""
int main(void) {
    struct dma_fence fences[129] = {{1,0,false},{-EIO,0,false},
                                   {0,0,false},{0,0,true}};
    struct dma_resv resv = {.count=4,.items=fences};
    struct amdgpu_bo bo = {.tbo={.base={.resv=&resv}}};
    struct amdgpu_vm vm = {.root={.bo=&bo}};

    fences[1].status = 1;
    fences[2].status = 1;
    assert(vi_kfd_wait_published_cs(&vm, 100) == 0);
    assert(!resv.locked);
    for (int i=0;i<4;i++) assert(fences[i].refs == 0);

    fences[1].status = -EIO;
    assert(vi_kfd_wait_published_cs(&vm, 100) == -EIO);
    assert(!resv.locked);
    for (int i=0;i<4;i++) assert(fences[i].refs == 0);

    fences[1].status = 1;
    fences[2].status = 0;
    assert(vi_kfd_wait_published_cs(&vm, 100) == -ETIMEDOUT);
    assert(!resv.locked);

    fences[2].status = 1;
    resv.locked = true;
    assert(vi_kfd_wait_published_cs(&vm, 100) == -EBUSY);
    resv.locked = false;

    clock_now = 100;
    assert(vi_kfd_wait_published_cs(&vm, 100) == -ETIMEDOUT);
    clock_now = 0;

    /* One clock snapshot per fence, even if time advances immediately. */
    resv.count = 1;
    clock_now = 99;
    clock_step = 2;
    clock_reads = 0;
    assert(vi_kfd_wait_published_cs(&vm, 100) == 0);
    assert(clock_reads == 1 && last_timeout == 1);
    assert(fences[0].refs == 0);

    /* Linux-style time comparison remains valid across unsigned wrap. */
    clock_now = ULONG_MAX - 2;
    clock_reads = 0;
    assert(vi_kfd_wait_published_cs(&vm, 2) == 0);
    assert(clock_reads == 1 && last_timeout == 5);
    clock_now = clock_step = 0;

    for (int i=0;i<129;i++) {
        fences[i].status=1;
        fences[i].refs=0;
        fences[i].kfd=false;
    }
    resv.count = 129;
    assert(vi_kfd_wait_published_cs(&vm, 100) == -E2BIG);
    assert(!resv.locked);
    for (int i=0;i<129;i++) assert(fences[i].refs == 0);

    vm.root.bo = NULL;
    assert(vi_kfd_wait_published_cs(&vm, 100) == -ENODEV);
    puts("nine native VI fence snapshot branches passed");
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as td:
            c = Path(td) / "native_drain.c"
            exe = Path(td) / "native_drain"
            c.write_text(header + "\n" + method.group(0) + "\n" + tail)
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            str(c), "-o", str(exe)], check=True, timeout=30)
            output = subprocess.run([str(exe)], check=True,
                                    capture_output=True, text=True, timeout=30)
            self.assertIn("nine native VI fence snapshot branches passed",
                          output.stdout)

    def test_native_gate_order_and_permanent_retention(self):
        patch = PATCH.read_text()
        names = json.loads(SERIES.read_text())["linux"]["drm_qualification_patches"]
        self.assertLess(names.index("gfx803-vi-kfd-flush-sequence-completion-candidate.patch"),
                        names.index(PATCH.name))
        self.assertEqual(patch.count("diff --git "), 2)
        self.assertIn("dma_resv_for_each_fence(&cursor, resv,", patch)
        self.assertIn("to_amdgpu_amdkfd_fence(f)", patch)
        self.assertIn("dma_fence_get_status(fences[i])", patch)
        self.assertIn("if (!dma_resv_trylock(resv))", patch)
        after = patch.split("static int vi_kfd_clear_userptr_cs", 1)[1]
        self.assertLess(after.index("vi_kfd_wait_published_cs(vm, deadline)"),
                        after.index("amdgpu_vm_update_range("))
        self.assertLess(after.index("amdgpu_vm_update_range("),
                        after.index("dma_fence_wait_timeout(fence"))
        self.assertLess(after.index("dma_fence_wait_timeout(fence"),
                        after.index("amdgpu_vm_flush_compute_tlb("))
        self.assertIn("memalloc_noreclaim_save()", after)
        self.assertIn("if (!READ_ONCE(process_info->retirement_cs_drain_error))", patch)
        self.assertIn("WRITE_ONCE(process_info->retirement_cs_drain_error, drain)", patch)
        self.assertEqual(patch.count("jiffies + msecs_to_jiffies(2000)"), 1)
        self.assertIn("vi_kfd_clear_userptr_cs(mem, vm, deadline)", patch)
        self.assertIn("if (ret || time_after_eq(jiffies, deadline))", patch)
        self.assertNotIn("deadline - jiffies", patch)
        self.assertNotIn("+\t\tWRITE_ONCE(process_info->retirement_userptr_halted, false)", patch)


if __name__ == "__main__":
    unittest.main()
