"""Native KFD TLB error-consumer and VI SVM shared-VM gate controls.

Compile source extracted from ordered v7.3 candidate patches. This is a
host-CPU regression, never GPU execution or physical invalidation proof.
"""
from pathlib import Path
import json
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
P24 = ROOT / "patches/linux/gfx803-kfd-checked-tlb-dma-unmap-candidate.patch"
P25 = ROOT / "patches/linux/gfx803-vi-svm-shared-cs-closure-candidate.patch"
MANIFEST = ROOT / "patches/gfx803-native-rfc-series.json"


def added_or_context_section(patch, path):
    text = patch.split("diff --git a/" + path + " b/" + path, 1)[1]
    text = text.split("\ndiff --git ", 1)[0]
    return "\n".join(line[1:] for line in text.splitlines()
                     if line[:1] in (" ", "+"))


def compile_and_run(test, source):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "native.c"
        binary = Path(tmp) / "native"
        path.write_text(source)
        subprocess.run(["cc", "-std=c11", "-O1", "-Wall", "-Wextra",
                        "-Werror", "-pthread", str(path), "-o", str(binary)],
                       check=True, timeout=30)
        proc = subprocess.run([str(binary)], check=True, capture_output=True,
                              text=True, timeout=30)
        test.assertIn("PASS", proc.stdout)


class KfdTlbStatusAndSvmTest(unittest.TestCase):
    def test_ordered_profile_build_and_error_flow(self):
        manifest = json.loads(MANIFEST.read_text())
        names = manifest["linux"]["drm_qualification_patches"]
        self.assertLess(names.index(P24.name), names.index(P25.name))
        self.assertIn(P25.name, names)
        builder = (ROOT / "scripts/gfx803_drm_qualification_build.py").read_text()
        self.assertIn("drivers/gpu/drm/amd/amdkfd/kfd_svm.o", builder)
        self.assertIn('"CONFIG_HSA_AMD_SVM=y" not in effective', builder)
        patch = P24.read_text()
        self.assertIn("+static inline int kfd_flush_tlb(", patch)
        self.assertIn("+\treturn amdgpu_vm_flush_compute_tlb(", patch)
        self.assertIn("+\t\terr = kfd_flush_tlb(peer_pdd);", patch)
        self.assertIn("+\t\t\tif (err)", patch)
        self.assertIn("+\t\t\t\tgoto sync_memory_failed;", patch)
        self.assertIn("amdgpu_amdkfd_gpuvm_dmaunmap_mem(", patch)
        self.assertEqual(patch.count("+\t\tr = kfd_flush_tlb(pdd);"), 2)

    def test_native_kfd_flush_wrapper_propagates_failure(self):
        patch = P24.read_text()
        section = added_or_context_section(
            patch, "drivers/gpu/drm/amd/amdkfd/kfd_priv.h")
        func = re.search(r"static inline int kfd_flush_tlb\(.*?^\}", section, re.S | re.M)
        self.assertIsNotNone(func)
        head = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
struct amdgpu_vm { int id; };
struct amdgpu_device { int id; };
struct kfd_node {
    struct amdgpu_device *adev;
    unsigned int xcc_mask;
};
struct kfd_process_device {
    struct kfd_node *dev;
    void *drm_priv;
};
#define TLB_FLUSH_HEAVYWEIGHT 2
static int status;
static struct amdgpu_vm *drm_priv_to_vm(void *v) {
    return (struct amdgpu_vm *)v;
}
static int amdgpu_vm_flush_compute_tlb(struct amdgpu_device *a,
                                      struct amdgpu_vm *v,
                                      unsigned int typ, unsigned int mask) {
    assert(a && v && typ == TLB_FLUSH_HEAVYWEIGHT && mask == 3);
    return status;
}
"""
        tail = r"""
int main(void) {
    struct amdgpu_device a = {0};
    struct amdgpu_vm vm = {0};
    struct kfd_node dev = {&a, 3};
    struct kfd_process_device pdd = {&dev, &vm};
    status = 0;
    assert(kfd_flush_tlb(&pdd) == 0);
    status = -5;
    assert(kfd_flush_tlb(&pdd) == -5);
    status = -110;
    assert(kfd_flush_tlb(&pdd) == -110);
    puts("KFD flush error propagation PASS");
    return 0;
}
"""
        compile_and_run(self, head + "\n" + func.group(0) + "\n" + tail)

    def test_svm_uses_shared_notifier_lock_and_never_unblocks(self):
        patch = P25.read_text()
        self.assertIn("WRITE_ONCE(vm->retirement_kfd_userptr_blocked, true)", patch)
        self.assertIn("WRITE_ONCE(info->retirement_userptr_halted, true)", patch)
        self.assertIn("mutex_lock(&adev->notifier_lock)", patch)
        self.assertIn("mutex_unlock(&adev->notifier_lock)", patch)
        self.assertIn("svm_range_vi_halt_shared_vm(p)", patch)
        self.assertIn("if (amdgpu_amdkfd_gpuvm_userptr_halted(process_info))", patch)
        self.assertIn("if (amdgpu_amdkfd_gpuvm_userptr_halted(p->kgd_process_info))", patch)
        self.assertNotIn("+\tWRITE_ONCE(info->retirement_userptr_halted, false)", patch)

    def test_svm_unmap_and_release_do_not_bypass_vi_admission(self):
        path = ROOT / "patches/linux/gfx803-vi-svm-unmap-release-closure-candidate.patch"
        s = path.read_text()
        self.assertEqual(s.count("diff --git "), 1)
        self.assertEqual(s.count("svm_range_vi_halt_shared_vm("), 2)
        self.assertIn("MMU_NOTIFY_RELEASE", s)
        self.assertIn("MMU_NOTIFY_UNMAP", s)
        self.assertIn("container_of(prange->svms, struct kfd_process, svms)", s)
        self.assertIn("svm_range_unmap_from_cpu(mni->mm, prange, start, last)", s)
        # This changes publication admission only, not the kernel's MMU
        # interval-notifier physical-retirement postcondition.
        self.assertNotIn("+\\t\\treturn false;", s)
        names = json.loads(MANIFEST.read_text())["linux"]["drm_qualification_patches"]
        self.assertLess(names.index(P25.name), names.index(path.name))

    def test_extracted_native_svm_notifier_guard(self):
        patch = P25.read_text()
        section = added_or_context_section(patch,
            "drivers/gpu/drm/amd/amdkfd/kfd_svm.c")
        func = re.search(r"static void svm_range_vi_halt_shared_vm\(.*?^\}",
                         section, re.S | re.M)
        self.assertIsNotNone(func)
        head = r"""
#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdio.h>
#define AMDGPU_FAMILY_VI 8
#define WRITE_ONCE(x,y) ((x)=(y))
#define mutex_lock pthread_mutex_lock
#define mutex_unlock pthread_mutex_unlock
struct amdgpu_vm { bool retirement_kfd_userptr_blocked; };
struct amdkfd_process_info { bool retirement_userptr_halted; };
struct amdgpu_device { int family; pthread_mutex_t notifier_lock; };
struct kfd_node { struct amdgpu_device *adev; };
struct kfd_process_device { struct kfd_node *dev; void *drm_priv; };
struct kfd_process {
    struct amdkfd_process_info *kgd_process_info;
    int n_pdds;
    struct kfd_process_device *pdds[4];
};
static struct amdgpu_vm *drm_priv_to_vm(void *p) {
    return (struct amdgpu_vm *)p;
}
"""
        tail = r"""
int main(void) {
    struct amdkfd_process_info info = {0};
    struct amdgpu_device a = {.family=AMDGPU_FAMILY_VI},
                         b = {.family=10};
    struct amdgpu_vm v1 = {0}, v2 = {0}, v3 = {0};
    struct kfd_node ka = {&a}, kb = {&b};
    struct kfd_process_device p1 = {&ka,&v1},
                              p2 = {&kb,&v2},
                              p3 = {&ka,&v3};
    struct kfd_process p = {.kgd_process_info=&info, .n_pdds=4,
                            .pdds={&p1,&p2,NULL,&p3}};
    pthread_mutex_init(&a.notifier_lock, NULL);
    pthread_mutex_init(&b.notifier_lock, NULL);
    svm_range_vi_halt_shared_vm(&p);
    assert(info.retirement_userptr_halted);
    assert(v1.retirement_kfd_userptr_blocked);
    assert(!v2.retirement_kfd_userptr_blocked);
    assert(v3.retirement_kfd_userptr_blocked);
    assert(pthread_mutex_trylock(&a.notifier_lock) == 0);
    pthread_mutex_unlock(&a.notifier_lock);
    struct kfd_process empty = {0};
    svm_range_vi_halt_shared_vm(&empty);
    pthread_mutex_destroy(&a.notifier_lock);
    pthread_mutex_destroy(&b.notifier_lock);
    puts("VI SVM native notifier admission PASS");
    return 0;
}
"""
        compile_and_run(self, head + "\n" + func.group(0) + "\n" + tail)


if __name__ == "__main__":
    unittest.main()
