"""Offline extracted native guard controls; no kernel or GPU operations."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

PATCH = Path(__file__).resolve().parents[1] / 'patches/linux/gfx803-vi-kfd-pm-debt-refusal-candidate.patch'


class PMDebtRefusalTests(unittest.TestCase):
    def test_guard_placement(self):
        s = PATCH.read_text()
        d = s.split('diff --git a/drivers/gpu/drm/amd/amdgpu/amdgpu_device.c', 1)[1]
        prepare, suspend = re.split(r'\n@@ -4537[^\n]*\n', d)
        call = '+\tr = amdgpu_amdkfd_pm_retirement_check(adev);'
        self.assertEqual(prepare.count(call), 2)
        self.assertLess(prepare.index(call), prepare.index('amdgpu_device_evict_resources(adev)'))
        self.assertLess(prepare.index('amdgpu_device_evict_resources(adev)'), prepare.rindex(call))
        self.assertLess(prepare.rindex(call), prepare.index('flush_delayed_work'))
        self.assertEqual(suspend.count(call), 1)
        self.assertLess(suspend.index(call), suspend.index('adev->in_suspend = true;'))
        for section in (prepare, suspend):
            self.assertEqual(section.count(call), section.count('+\tif (r)\n+\t\treturn r;'))

    def test_exact_native_helper_both_configurations(self):
        added = '\n'.join(l[1:] for l in PATCH.read_text().splitlines()
                          if l.startswith('+') and not l.startswith('+++'))
        m = re.search(r'int amdgpu_amdkfd_pm_retirement_check\(struct amdgpu_device \*adev\)\n\{.*?\n\}', added, re.S)
        self.assertIsNotNone(m)
        prefix = r'''
#include <stdbool.h>
#include <errno.h>
#include <assert.h>
#include <stdio.h>
#define IS_ENABLED(x) (x)
#define READ_ONCE(x) (x)
#define AMDGPU_FAMILY_VI 1
struct kfd_dev { bool gtt_retirement_uncertain; };
struct amdgpu_device { int family; bool vf; struct { struct kfd_dev *dev; } kfd; };
static inline bool amdgpu_sriov_vf(struct amdgpu_device *adev) { return adev->vf; }
'''
        suffix = r'''
int main(void) {
    unsigned n = 0;
    for (int family=0; family<2; ++family)
    for (int vf=0; vf<2; ++vf)
    for (int present=0; present<2; ++present)
    for (int debt=0; debt<2; ++debt) {
        struct kfd_dev k = { .gtt_retirement_uncertain = debt };
        struct amdgpu_device d = { .family = family, .vf = vf,
                                    .kfd = { .dev = present ? &k : NULL } };
        int expected = CONFIG_HSA_AMD && family && !vf && present && debt ? -EBUSY : 0;
        assert(amdgpu_amdkfd_pm_retirement_check(&d) == expected);
        assert(k.gtt_retirement_uncertain == (bool)debt);
        assert(d.kfd.dev == (present ? &k : NULL));
        ++n;
    }
    printf("%u native helper cases PASS\n", n);
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp) / 'guard.c', Path(tmp) / 'guard'
            src.write_text(prefix + m.group(0) + '\n' + suffix)
            for config in (0, 1):
                with self.subTest(config=config):
                    subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror',
                                    '-Wno-unused-parameter', f'-DCONFIG_HSA_AMD={config}',
                                    str(src), '-o', str(exe)], check=True, timeout=30)
                    r = subprocess.run([str(exe)], check=True, capture_output=True,
                                       text=True, timeout=30)
                    self.assertIn('16 native helper cases PASS', r.stdout)


if __name__ == '__main__':
    unittest.main()
