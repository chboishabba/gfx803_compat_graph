"""Isolated CPU controls for an excluded negative-control patch, not recovery."""
from pathlib import Path
import json
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-vi-userptr-exclusion-control.patch"


class ViUserptrExclusion(unittest.TestCase):
    def test_excluded_from_manifest(self):
        manifest = json.loads((ROOT / "patches/gfx803-native-rfc-series.json").read_text())
        for key, value in manifest["linux"].items():
            if isinstance(value, list):
                self.assertNotIn(PATCH.name, value, key)

    def test_native_guard_before_mutation(self):
        patch = PATCH.read_text()
        guard = "\n".join(line[1:] for line in patch.splitlines()
                          if line.startswith("+") and not line.startswith("+++"))
        self.assertLess(patch.index("return -EOPNOTSUPP"), patch.index("if (!bo->ttm)"))
        code = r"""
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#define AMDGPU_FAMILY_VI 8
struct amdgpu_device { int family; };
struct ttm_buffer_object { struct amdgpu_device *bdev; void *ttm; };
static struct amdgpu_device *amdgpu_ttm_adev(struct amdgpu_device *d) { return d; }
static int reached_original;
static int control(struct ttm_buffer_object *bo) {
""" + guard + r"""
    reached_original++;
    return 0;
}
int main(void) {
    struct amdgpu_device vi = {8}, other = {9};
    struct ttm_buffer_object bo = {&vi, NULL};
    assert(control(&bo) == -EOPNOTSUPP && !bo.ttm && reached_original == 0);
    bo.ttm = &bo;
    assert(control(&bo) == -EOPNOTSUPP && bo.ttm == &bo && reached_original == 0);
    bo.bdev = &other;
    assert(control(&bo) == 0 && reached_original == 1);
    puts("3/3 isolated admission controls PASS");
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / "test.c", Path(tmp) / "test"
            src.write_text(code)
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            str(src), "-o", str(exe)], check=True, timeout=30)
            result = subprocess.run([str(exe)], check=True, timeout=30,
                                    capture_output=True, text=True)
            self.assertIn("3/3 isolated admission controls PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
