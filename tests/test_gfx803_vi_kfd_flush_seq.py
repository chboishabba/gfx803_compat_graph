"""CPU-only native VI KFD TLB cache completion test.

Extracts the actual added C branch from the native patch and compiles it
with synchronization/status fakes. Does not assert ASIC invalidate ack.
"""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

PATCH = (Path(__file__).resolve().parents[1] / "patches/linux" /
         "gfx803-vi-kfd-flush-sequence-completion-candidate.patch")


class KfdViFlushSequence(unittest.TestCase):
    def test_native_sequence_branch_status_and_concurrency(self):
        src = PATCH.read_text()
        added = "\n".join(line[1:] for line in src.splitlines()
                          if line.startswith("+") and not line.startswith("+++"))
        match = re.search(r"^\tif \(adev->family == AMDGPU_FAMILY_VI\) \{\n"
                          r"[\s\S]*?^\t\}", added, re.M)
        self.assertIsNotNone(match)
        prefix = r"""
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdio.h>
#include <time.h>
#define AMDGPU_FAMILY_VI 8
#define for_each_inst(i, mask) for ((i) = 0; (i) < 32; ++(i)) if ((mask) & (1U << (i)))
typedef atomic_llong atomic64_t;
static long long atomic64_read(atomic64_t *p) { return atomic_load(p); }
static void atomic64_set(atomic64_t *p, long long x) { atomic_store(p, x); }
struct amdgpu_device { int family; };
struct amdgpu_vm {
    atomic64_t tlb_seq;
    atomic64_t kfd_last_flushed_seq;
    pthread_mutex_t kfd_vi_tlb_flush_lock;
    int pasid;
};
static unsigned long long amdgpu_vm_tlb_seq(struct amdgpu_vm *vm) {
    return (unsigned long long)atomic64_read(&vm->tlb_seq);
}
#define mutex_lock(x) pthread_mutex_lock(x)
#define mutex_unlock(x) pthread_mutex_unlock(x)
static atomic_int flush_calls, flush_active, fail_flush, slow_flush;
static int amdgpu_gmc_flush_gpu_tlb_pasid(struct amdgpu_device *adev,
                                         int pasid, unsigned int flush_type,
                                         bool all_hub, int xcc) {
    struct timespec pause = {0, 30000000};
    (void)adev; (void)pasid; (void)flush_type; (void)all_hub; (void)xcc;
    atomic_fetch_add(&flush_calls, 1);
    atomic_store(&flush_active, 1);
    if (atomic_load(&slow_flush))
        nanosleep(&pause, NULL);
    atomic_store(&flush_active, 0);
    return atomic_load(&fail_flush) ? -EIO : 0;
}
static int vi_flush(struct amdgpu_device *adev, struct amdgpu_vm *vm,
                    unsigned int flush_type, unsigned int xcc_mask) {
    unsigned long long tlb_seq = amdgpu_vm_tlb_seq(vm);
    int r = 0, xcc = 0;
"""
        suffix = r"""
    (void)tlb_seq;
    return -ENOTSUP;
}
struct args { struct amdgpu_device *adev; struct amdgpu_vm *vm; int result; };
static void *thread_flush(void *ctx) {
    struct args *a = ctx;
    a->result = vi_flush(a->adev, a->vm, 0, 1);
    return NULL;
}
int main(void) {
    struct amdgpu_device adev = { .family = AMDGPU_FAMILY_VI };
    struct amdgpu_vm vm = { .pasid = 11 };
    atomic_store(&vm.tlb_seq, 1);
    pthread_mutex_init(&vm.kfd_vi_tlb_flush_lock, NULL);

    assert(vi_flush(&adev, &vm, 0, 1) == 0);
    assert(atomic_load(&flush_calls) == 1 &&
           atomic64_read(&vm.kfd_last_flushed_seq) == 1);
    assert(vi_flush(&adev, &vm, 0, 1) == 0);
    assert(atomic_load(&flush_calls) == 1);

    atomic_store(&vm.tlb_seq, 2);
    atomic_store(&fail_flush, 1);
    assert(vi_flush(&adev, &vm, 0, 1) == -EIO);
    assert(atomic64_read(&vm.kfd_last_flushed_seq) == 1);
    atomic_store(&fail_flush, 0);
    assert(vi_flush(&adev, &vm, 0, 1) == 0);
    assert(atomic64_read(&vm.kfd_last_flushed_seq) == 2);

    atomic_store(&vm.tlb_seq, 3);
    assert(vi_flush(&adev, &vm, 0, 0) == -EINVAL);
    assert(atomic64_read(&vm.kfd_last_flushed_seq) == 2);

    atomic_store(&slow_flush, 1);
    struct args first = {&adev, &vm, 0}, second = {&adev, &vm, 0};
    pthread_t a, b;
    assert(pthread_create(&a, NULL, thread_flush, &first) == 0);
    struct timespec pause = {0, 1000000};
    while (!atomic_load(&flush_active))
        nanosleep(&pause, NULL);
    assert(pthread_create(&b, NULL, thread_flush, &second) == 0);
    assert(pthread_join(a, NULL) == 0);
    assert(pthread_join(b, NULL) == 0);
    assert(first.result == 0 && second.result == 0);
    assert(atomic64_read(&vm.kfd_last_flushed_seq) == 3);
    assert(atomic_load(&flush_calls) == 4);
    pthread_mutex_destroy(&vm.kfd_vi_tlb_flush_lock);
    puts("native VI flush: cache, failure, retry, zero mask, two callers PASS");
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "vi_flush.c"
            executable = Path(td) / "vi_flush"
            source.write_text(prefix + match.group(0) + suffix)
            subprocess.run(["cc", "-std=c11", "-O1", "-Wall", "-Wextra",
                            "-Werror", "-pthread", str(source), "-o",
                            str(executable)], check=True, timeout=30)
            run = subprocess.run([str(executable)], capture_output=True,
                                 text=True, check=True, timeout=30)
            self.assertIn("two callers PASS", run.stdout)

    def test_no_replacement_of_non_vi_fast_path(self):
        patch = PATCH.read_text()
        self.assertIn("+\tif (adev->family == AMDGPU_FAMILY_VI)", patch)
        self.assertIn(" atomic64_xchg(&vm->kfd_last_flushed_seq, tlb_seq)", patch)
        self.assertIn("+\tmutex_init(&vm->kfd_vi_tlb_flush_lock);", patch)
        self.assertIn("+\tstruct mutex\t\tkfd_vi_tlb_flush_lock;", patch)


if __name__ == "__main__":
    unittest.main()
