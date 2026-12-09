"""Native source and C guard checks for the VI KFD/DRM publication join.

Qualifies only the fail-closed CPU publication decision and declared lock
discipline. Not a physical retirement, notifier execution or GPU test.
"""
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-vi-kfd-userptr-cs-refusal-candidate.patch"
MANIFEST = ROOT / "patches/gfx803-native-rfc-series.json"


class ViKfdCsRefusal(unittest.TestCase):
    def test_native_ownership_and_publication_anchors(self):
        patch = PATCH.read_text()
        names = json.loads(MANIFEST.read_text())["linux"]["drm_qualification_patches"]
        self.assertIn(PATCH.name, names)
        self.assertLess(names.index("gfx803-vi-cs-publication-seal-candidate.patch"),
                        names.index(PATCH.name))
        self.assertLess(names.index("gfx803-vi-cs-publication-seal-candidate.patch"),
                        names.index(PATCH.name))
        sections = re.split(r"^diff --git a/", patch, flags=re.M)
        self.assertEqual(len(sections) - 1, 4)
        cs = next(s for s in sections if s.startswith(
            "drivers/gpu/drm/amd/amdgpu/amdgpu_cs.c"))
        kfd = next(s for s in sections if s.startswith(
            "drivers/gpu/drm/amd/amdgpu/amdgpu_amdkfd_gpuvm.c"))
        self.assertIn("amdgpu_vm_retirement_exit(p->adev, vm)", cs)
        self.assertIn("return -ESHUTDOWN;", cs)
        self.assertIn("p->fence = dma_fence_get", cs)
        self.assertLess(cs.index("+\tif (p->adev->family"),
                        cs.index(" p->fence = dma_fence_get"))
        self.assertIn("mutex_lock(&mem->process_info->notifier_lock)", kfd)
        self.assertIn("mutex_unlock(&mem->process_info->notifier_lock)", kfd)
        self.assertIn("kfd_mem_detach(mem, entry)", kfd)
        self.assertIn("WRITE_ONCE(vm->retirement_kfd_userptr_blocked, true)", kfd)
        self.assertIn("WRITE_ONCE(avm->retirement_kfd_userptr_blocked, true)", kfd)
        self.assertNotIn("+\t\tWRITE_ONCE(vm->retirement_kfd_userptr_blocked, false)", kfd)
        notifier = kfd.split("mmu_interval_set_seq(mni, cur_seq);", 1)[1]
        self.assertLess(notifier.index("WRITE_ONCE(vm->retirement_kfd_userptr_blocked"),
                        notifier.index("if (++process_info->evicted_bos == 1)"))

    def test_exact_new_cs_guard_compiles_and_refuses(self):
        patch = PATCH.read_text()
        added = "\n".join(line[1:] for line in patch.splitlines()
                          if line.startswith("+") and not line.startswith("+++"))
        match = re.search(
            r"if \(p->adev->family == AMDGPU_FAMILY_VI &&\n"
            r"\s+READ_ONCE\(vm->retirement_kfd_userptr_blocked\)\) \{\n"
            r".*?^\s*\}", added, flags=re.M | re.S)
        self.assertIsNotNone(match)
        prefix = r"""
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdio.h>
#define AMDGPU_FAMILY_VI 8
#define READ_ONCE(x) (x)
#define mutex_unlock pthread_mutex_unlock
struct amdgpu_device { int family; pthread_mutex_t notifier_lock; };
struct amdgpu_vm { bool retirement_kfd_userptr_blocked; int reader; };
struct parser { struct amdgpu_device *adev; };
static void amdgpu_vm_retirement_exit(struct amdgpu_device *adev,
                                     struct amdgpu_vm *vm) {
    (void)adev;
    assert(vm->reader == 1);
    vm->reader = 0;
}
static int publish(struct parser *p, struct amdgpu_vm *vm, int *count) {
    pthread_mutex_lock(&p->adev->notifier_lock);
    vm->reader = 1;
"""
        suffix = r"""
    (*count)++;
    amdgpu_vm_retirement_exit(p->adev, vm);
    pthread_mutex_unlock(&p->adev->notifier_lock);
    return 0;
}
static void invalidate(struct parser *p, struct amdgpu_vm *vm) {
    pthread_mutex_lock(&p->adev->notifier_lock);
    vm->retirement_kfd_userptr_blocked = true;
    pthread_mutex_unlock(&p->adev->notifier_lock);
}
int main(void) {
    struct amdgpu_device adev = { .family = AMDGPU_FAMILY_VI };
    struct amdgpu_vm vm = {0};
    struct parser p = { .adev = &adev };
    int count = 0;
    pthread_mutex_init(&adev.notifier_lock, NULL);
    assert(publish(&p, &vm, &count) == 0 && count == 1 && !vm.reader);
    invalidate(&p, &vm);
    assert(publish(&p, &vm, &count) == -ESHUTDOWN);
    assert(count == 1 && !vm.reader);
    assert(pthread_mutex_trylock(&adev.notifier_lock) == 0);
    pthread_mutex_unlock(&adev.notifier_lock);
    adev.family = 10;
    assert(publish(&p, &vm, &count) == 0 && count == 2 && !vm.reader);
    adev.family = AMDGPU_FAMILY_VI;
    assert(publish(&p, &vm, &count) == -ESHUTDOWN && count == 2);
    pthread_mutex_destroy(&adev.notifier_lock);
    puts("VI KFD/DRM guard: four native decision branches passed");
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "guard.c"
            binary = Path(tmp) / "guard"
            src.write_text(prefix + match.group(0) + suffix)
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-pthread", str(src), "-o", str(binary)],
                           check=True, timeout=30)
            out = subprocess.run([str(binary)], check=True,
                                 text=True, capture_output=True, timeout=30)
            self.assertIn("four native decision branches passed", out.stdout)


if __name__ == "__main__":
    unittest.main()
