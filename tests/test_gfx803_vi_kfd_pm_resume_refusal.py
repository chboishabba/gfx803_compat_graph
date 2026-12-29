"""Offline extracted resume-wrapper tests, not native lifetime qualification."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / 'patches/linux/gfx803-vi-kfd-pm-resume-refusal-candidate.patch'
ENTRY = ROOT / 'patches/linux/gfx803-vi-kfd-pm-debt-refusal-candidate.patch'

ORIGINAL = '''int amdgpu_amdkfd_resume(struct amdgpu_device *adev, bool resume_proc)
{
	int r = 0;

	if (adev->kfd.dev) {
		if (adev->in_s0ix)
			r = kgd2kfd_start_sched_all_nodes(adev->kfd.dev);
		else
			r = kgd2kfd_resume(adev->kfd.dev, resume_proc);
	}

	return r;
}

void amdgpu_amdkfd_suspend_process(struct amdgpu_device *adev)
{
	if (adev->kfd.dev)
		kgd2kfd_suspend_process(adev->kfd.dev);
}

int amdgpu_amdkfd_resume_process(struct amdgpu_device *adev)
{
	int r = 0;

	if (adev->kfd.dev)
		r = kgd2kfd_resume_process(adev->kfd.dev);

	return r;
}
'''
PREFIX = r'''
#include <assert.h>
#include <stdbool.h>
#include <errno.h>
#include <stdio.h>
#define IS_ENABLED(x) (x)
#define READ_ONCE(x) (x)
#define AMDGPU_FAMILY_VI 1
struct kfd_dev { bool gtt_retirement_uncertain; };
struct amdgpu_device { int family; bool vf, in_s0ix; struct { struct kfd_dev *dev; } kfd; };
static inline bool amdgpu_sriov_vf(struct amdgpu_device *a) { return a->vf; }
static int starts, resumes, process, rc;
static int kgd2kfd_start_sched_all_nodes(struct kfd_dev *k) { (void)k; ++starts; return rc; }
static int kgd2kfd_resume(struct kfd_dev *k, bool p) { (void)k; (void)p; ++resumes; return rc; }
static void kgd2kfd_suspend_process(struct kfd_dev *k) { (void)k; }
static int kgd2kfd_resume_process(struct kfd_dev *k) { (void)k; ++process; return rc; }
'''
SUFFIX = r'''
int main(void) {
    unsigned n=0;
    for(int family=0;family<2;++family)
    for(int vf=0;vf<2;++vf)
    for(int present=0;present<2;++present)
    for(int debt=0;debt<2;++debt)
    for(int s0ix=0;s0ix<2;++s0ix)
    for(int proc=0;proc<2;++proc)
    for(int fail=0;fail<2;++fail) {
        struct kfd_dev k={.gtt_retirement_uncertain=debt};
        struct amdgpu_device a={.family=family,.vf=vf,.in_s0ix=s0ix,.kfd={.dev=present?&k:NULL}};
        bool blocked=CONFIG_HSA_AMD && family && !vf && present && debt;
        bool called=present && !blocked;
        rc=fail?-EIO:0;
        starts=resumes=process=0;
        int expected=blocked?-EBUSY:called?rc:0;
        assert(amdgpu_amdkfd_resume(&a,proc)==expected);
        assert(starts==(called&&s0ix) && resumes==(called&&!s0ix) && !process);
        assert(amdgpu_amdkfd_resume_process(&a)==expected);
        assert(process==called && k.gtt_retirement_uncertain==(bool)debt);
        ++n;
    }
    printf("%u paired decisions PASS\n",n);
}
'''

class ResumeRefusal(unittest.TestCase):
    def test_wrappers(self):
        added='\n'.join(l[1:] for l in ENTRY.read_text().splitlines() if l.startswith('+') and not l.startswith('+++'))
        m=re.search(r'int amdgpu_amdkfd_pm_retirement_check\(struct amdgpu_device \*adev\)\n\{.*?\n\}',added,re.S)
        self.assertIsNotNone(m)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            p=root/'drivers/gpu/drm/amd/amdgpu/amdgpu_amdkfd.c'
            p.parent.mkdir(parents=True)
            p.write_text(ORIGINAL)
            for flags in (['--check'],[]):
                subprocess.run(['git','apply',*flags,str(PATCH)],cwd=root,check=True,timeout=30)
            src=root/'fixture.c'
            src.write_text(PREFIX+m.group(0)+'\n'+p.read_text()+SUFFIX)
            for config in (0,1):
                subprocess.run(['cc','-std=gnu11','-Wall','-Wextra','-Werror','-Wno-unused-parameter',f'-DCONFIG_HSA_AMD={config}',str(src),'-o',str(root/'test')],check=True,timeout=30)
                r=subprocess.run([str(root/'test')],check=True,text=True,capture_output=True,timeout=30)
                self.assertIn('128 paired decisions PASS',r.stdout)

if __name__=='__main__':
    unittest.main()
