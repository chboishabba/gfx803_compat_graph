"""CPU-only controls for VI userptr KFD->DRM->DQM fail-closed admission.

The native helper is compiled from the candidate source. The state-space
test examines ordering only, not GPU execution, IOMMU drain, or TLB completion.
"""
from itertools import permutations
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCHES = ROOT / "patches/linux"
SERIES = ROOT / "patches/gfx803-native-rfc-series.json"
BUILD = ROOT / "scripts/gfx803_drm_qualification_build.py"


class KfdQueueHaltTest(unittest.TestCase):
    def _source(self, filename):
        return (PATCHES / filename).read_text()

    def test_manifest_dependency_and_native_build_targets(self):
        names = json.loads(SERIES.read_text())["linux"]["drm_qualification_patches"]
        required = [
            "gfx803-vi-cs-publication-seal-candidate.patch",
            "gfx803-vi-kfd-userptr-cs-refusal-candidate.patch",
            "gfx803-vi-kfd-userptr-queue-readmission-candidate.patch",
            "gfx803-vi-kfd-dqm-publication-gate-candidate.patch",
            "gfx803-vi-kfd-terminal-owner-retain-candidate.patch",
            "gfx803-vi-kfd-unmapped-alias-closure-candidate.patch",
        ]
        start = names.index(required[0])
        self.assertEqual(names[start:start + len(required)], required)
        b = BUILD.read_text()
        for target in ("amdgpu_amdkfd_gpuvm", "kfd_process.o",
                       "kfd_chardev.o", "kfd_device_queue_manager.o"):
            with self.subTest(target=target):
                self.assertIn(target, b)
        self.assertIn('"CONFIG_HSA_AMD=y" not in effective', b)
        self.assertIn('"CONFIG_DRM_AMDGPU_USERPTR=y" not in effective', b)

    def test_real_kfd_halt_is_sticky_and_worker_does_not_spin(self):
        source = self._source("gfx803-vi-kfd-userptr-queue-readmission-candidate.patch")
        self.assertIn("WRITE_ONCE(process_info->retirement_userptr_halted, true)", source)
        self.assertIn("WRITE_ONCE(mem->process_info->retirement_userptr_halted, true)", source)
        self.assertNotIn("+\tWRITE_ONCE(process_info->retirement_userptr_halted, false)", source)
        self.assertIn("amdgpu_amdkfd_gpuvm_userptr_halted(mem->process_info)", source)
        self.assertIn("if (evicted_bos &&", source)
        self.assertIn("!READ_ONCE(process_info->retirement_userptr_halted)", source)
        self.assertIn("+\t\treturn -ESHUTDOWN;", source)
        # An interrupted worker must not reset the KFD eviction count or resume.
        self.assertIn("if (process_info->evicted_bos != evicted_bos ||", source)
        self.assertIn("READ_ONCE(process_info->retirement_userptr_halted)", source)
        self.assertIn("if (evicted_bos &&", source)

    def test_both_native_dqm_modes_guard_create_and_restore(self):
        source = self._source("gfx803-vi-kfd-dqm-publication-gate-candidate.patch")
        self.assertEqual(len(re.findall(r"^diff --git ", source, re.M)), 1)
        self.assertEqual(len(re.findall(r"^@@ ", source, re.M)), 5)
        self.assertEqual(source.count("+\tif (amdgpu_amdkfd_gpuvm_userptr_halted("), 5)
        self.assertIn("goto out_free_mqd;", source)
        self.assertIn("goto out_deallocate_doorbell;", source)
        self.assertIn("+\t\tret = -ESHUTDOWN;", source)
        self.assertIn("+\t\tretval = -ESHUTDOWN;", source)
        self.assertIn("mqd_mgr->free_mqd", source)
        self.assertIn("dqm_unlock(dqm)", source)

    def test_terminal_process_owner_is_not_freed_on_userptr_debt(self):
        p = self._source("gfx803-vi-kfd-terminal-owner-retain-candidate.patch")
        self.assertEqual(len(re.findall(r"^diff --git ", p, re.M)), 2)
        self.assertEqual(len(re.findall(r"^@@ ", p, re.M)), 4)
        # Refuse before unmapping or releasing GEM objects. The original
        # KFD cleanup process is not allowed to destroy an uncertain owner.
        self.assertIn("if (amdgpu_amdkfd_gpuvm_userptr_halted(process_info))", p)
        self.assertEqual(p.count("if (amdgpu_amdkfd_gpuvm_userptr_halted(mem->process_info))"), 2)
        self.assertIn("kfd_debugfs_remove_process(p);", p)
        self.assertIn("kfd_process_remove_sysfs(p);", p)
        self.assertIn("KFD: retaining uncertain VI userptr process", p)
        owner = p.split("diff --git a/drivers/gpu/drm/amd/amdkfd/kfd_process.c", 1)[1]
        self.assertLess(owner.index("if (amdgpu_amdkfd_gpuvm_userptr_halted("),
                        owner.index("/* Signal the eviction fence"))
        self.assertIn("+\\t\\treturn;", owner)

    def test_logical_unmap_does_not_reopen_vi_translation(self):
        source = self._source("gfx803-vi-kfd-unmapped-alias-closure-candidate.patch")
        self.assertEqual(len(re.findall(r"^diff --git ", source, re.M)), 2)
        self.assertEqual(len(re.findall(r"^@@ ", source, re.M)), 3)
        self.assertIn("amdgpu_ttm_adev(mem->bo->tbo.bdev)", source)
        self.assertIn("WRITE_ONCE(process_info->retirement_userptr_halted, true)", source)
        # This negative control is the failure in the previous patch:
        # is_mapped=false may still refer to a stale hardware TLB entry.
        self.assertIn("-\t\tif (!attachment->is_mapped || !attachment->bo_va ||", source)
        self.assertIn("+\t\tif (!attachment->bo_va || adev->family != AMDGPU_FAMILY_VI)", source)
        self.assertIn("amdgpu_amdkfd_gpuvm_userptr_halted(vm->process_info)", source)
        self.assertIn("#include \"amdgpu_amdkfd.h\"", source)
        self.assertNotIn("+\tif (p->adev->family == AMDGPU_FAMILY_VI &&\n+\t    READ_ONCE(vm->retirement_kfd_userptr_blocked))", source)

    def test_native_process_halt_helper_compiles(self):
        source = self._source("gfx803-vi-kfd-userptr-queue-readmission-candidate.patch")
        added = "\n".join(line[1:] for line in source.splitlines()
                          if line.startswith("+") and not line.startswith("+++"))
        found = re.search(
            r"bool amdgpu_amdkfd_gpuvm_userptr_halted\(void \*context\)\n"
            r"\{[\s\S]*?^\}", added, re.M)
        self.assertIsNotNone(found)
        header = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdio.h>
struct amdkfd_process_info { _Atomic bool retirement_userptr_halted; };
#define READ_ONCE(x) atomic_load_explicit(&(x), memory_order_acquire)
"""
        tail = r"""
int main(void) {
    struct amdkfd_process_info info = {0};
    assert(!amdgpu_amdkfd_gpuvm_userptr_halted(NULL));
    assert(!amdgpu_amdkfd_gpuvm_userptr_halted(&info));
    atomic_store_explicit(&info.retirement_userptr_halted, true,
                          memory_order_release);
    assert(amdgpu_amdkfd_gpuvm_userptr_halted(&info));
    puts("native process halt helper passed");
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src, binary = Path(tmp) / "halt.c", Path(tmp) / "halt"
            src.write_text(header + "\n" + found.group(0) + "\n" + tail)
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            str(src), "-o", str(binary)], check=True, timeout=30)
            output = subprocess.run([str(binary)], check=True, timeout=30,
                                    capture_output=True, text=True)
            self.assertIn("native process halt helper passed", output.stdout)

    def test_dqm_publication_and_notifier_eviction_ordering(self):
        # This is a finite ordering proof under one mutex. It deliberately
        # assumes the native KFD eviction completes; an eviction failure is
        # not promoted to safe physical retirement.
        covered = 0
        for order in permutations(("create", "invalidate", "evict")):
            if order.index("invalidate") > order.index("evict"):
                continue
            halted = False
            running = False
            for event in order:
                if event == "invalidate":
                    halted = True
                elif event == "create":
                    if not halted:
                        running = True
                else:
                    running = False
            self.assertTrue(halted)
            self.assertFalse(running)
            covered += 1
        self.assertEqual(covered, 3)


if __name__ == "__main__":
    unittest.main()
