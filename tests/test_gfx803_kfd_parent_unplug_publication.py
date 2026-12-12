"""CPU-only control-flow checks of the exact added native wrappers."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-kfd-parent-unplug-publication-candidate.patch"

HEAD = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <errno.h>
#include <stdio.h>
struct amdgpu_device { int family; bool unplugged; };
struct kgd_mem { int unused; };
#define AMDGPU_FAMILY_VI 8
#define adev_to_drm(adev) (adev)
static unsigned enters, exits, calls, held;
static int outcome;
static bool drm_dev_enter(struct amdgpu_device *adev, int *idx) {
 ++enters;
 if (adev->unplugged) return false;
 *idx=37; ++held; return true;
}
static void drm_dev_exit(int idx) { assert(idx==37 && held==1); --held; ++exits; }
static int inner(struct amdgpu_device *adev) {
 assert(held==(adev->family==AMDGPU_FAMILY_VI?1u:0u)); ++calls; return outcome;
}
static int amdgpu_amdkfd_gpuvm_alloc_memory_of_gpu_inner(struct amdgpu_device *adev, uint64_t va, uint64_t size, void *drm_priv, struct kgd_mem **mem, uint64_t *offset, uint32_t flags, bool criu_resume) {
 (void)va; (void)size; (void)drm_priv; (void)mem; (void)offset; (void)flags; (void)criu_resume; return inner(adev);
}
static int amdgpu_amdkfd_gpuvm_map_memory_to_gpu_inner(struct amdgpu_device *adev, struct kgd_mem *mem, void *drm_priv) {
 (void)mem; (void)drm_priv; return inner(adev);
}
static int amdgpu_amdkfd_gpuvm_import_dmabuf_fd_inner(struct amdgpu_device *adev, int fd, uint64_t va, void *drm_priv, struct kgd_mem **mem, uint64_t *size, uint64_t *mmap_offset) {
 (void)fd; (void)va; (void)drm_priv; (void)mem; (void)size; (void)mmap_offset; return inner(adev);
}
"""
TAIL = r"""
static int invoke(int which, struct amdgpu_device *adev) {
 switch(which) {
 case 0: return amdgpu_amdkfd_gpuvm_alloc_memory_of_gpu(adev, 0, 0, NULL, NULL, NULL, 0, false);
 case 1: return amdgpu_amdkfd_gpuvm_map_memory_to_gpu(adev, NULL, NULL);
 default: return amdgpu_amdkfd_gpuvm_import_dmabuf_fd(adev, 0, 0, NULL, NULL, NULL, NULL);
 }
}
int main(void) {
 unsigned n=0;
 for(int which=0; which<3; ++which) for(int vi=0; vi<2; ++vi) for(int unplug=0; unplug<2; ++unplug) for(int err=0; err<2; ++err) {
  struct amdgpu_device adev={vi?8:9,unplug};
  outcome=err?-EIO:0;
  enters=exits=calls=held=0;
  int r=invoke(which,&adev);
  bool deny=vi&&unplug;
  assert(r==(deny?-ENODEV:outcome));
  assert(enters==(unsigned)vi && exits==(unsigned)(vi&&!unplug) && calls==(unsigned)!deny && held==0);
  ++n;
 }
 printf("%u/%u CPU wrapper scenarios passed\n",n,n);
}
"""

class ParentPublicationTest(unittest.TestCase):
    def test_outer_source_guards(self):
        added = "\n".join(l[1:] for l in PATCH.read_text().splitlines()
                          if l.startswith("+") and not l.startswith("+++"))
        self.assertEqual(added.count("kfd_vi_ioctl_parent_enter("), 6)
        self.assertEqual(added.count("kfd_vi_ioctl_parent_exit(unplug_idx, unplug_held)"), 10)
        self.assertIn("devices_arr[0] != GET_GPU_ID(args->handle)", added)
        self.assertIn("if (unplug_held && (args->n_devices != 1", added)

    def test_exact_wrappers(self):
        added = "\n".join(l[1:] for l in PATCH.read_text().splitlines()
                          if l.startswith("+") and not l.startswith("+++"))
        wrappers = re.findall(r"^int amdgpu_amdkfd_gpuvm_(?:alloc_memory_of_gpu|map_memory_to_gpu|import_dmabuf_fd)\([\s\S]*?^\}", added, re.M)
        self.assertEqual(len(wrappers), 3)
        for w in wrappers:
            self.assertEqual(w.count("drm_dev_enter("), 1)
            self.assertEqual(w.count("drm_dev_exit("), 1)
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp)/"wrapper.c", Path(tmp)/"wrapper"
            src.write_text(HEAD + "\n".join(wrappers) + "\n" + TAIL)
            subprocess.run(["cc", "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                            str(src), "-o", str(exe)], check=True, timeout=30)
            out = subprocess.check_output([str(exe)], text=True, timeout=30)
            self.assertIn("24/24 CPU wrapper scenarios passed", out)

if __name__ == "__main__":
    unittest.main()
