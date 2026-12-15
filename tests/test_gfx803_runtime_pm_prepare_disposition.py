"""Extracted runtime PM bookkeeping fixture; no device or kernel operations."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

PATCH = Path(__file__).resolve().parents[1] / 'patches/linux/gfx803-runtime-pm-prepare-disposition-candidate.patch'

# Original contiguous v7.3 runtime suspend function, whitespace retained.
ORIGINAL = '''static int amdgpu_pmops_runtime_suspend(struct device *dev)
{
	struct pci_dev *pdev = to_pci_dev(dev);
	struct drm_device *drm_dev = pci_get_drvdata(pdev);
	struct amdgpu_device *adev = drm_to_adev(drm_dev);
	int ret, i;

	ret = amdgpu_pmops_runtime_checks(dev);
	if (ret)
		return ret;

	/* wait for all rings to drain before suspending */
	for (i = 0; i < AMDGPU_MAX_RINGS; i++) {
		struct amdgpu_ring *ring = adev->rings[i];

		if (ring && ring->sched.ready) {
			ret = amdgpu_fence_wait_empty(ring);
			if (ret)
				return -EBUSY;
		}
	}

	adev->in_runpm = true;
	if (adev->pm.rpm_mode == AMDGPU_RUNPM_PX)
		drm_dev->switch_power_state = DRM_SWITCH_POWER_CHANGING;

	/*
	 * By setting mp1_state as PP_MP1_STATE_UNLOAD, MP1 will do some
	 * proper cleanups and put itself into a state ready for PNP. That
	 * can address some random resuming failure observed on BOCO capable
	 * platforms.
	 * TODO: this may be also needed for PX capable platform.
	 */
	if (adev->pm.rpm_mode == AMDGPU_RUNPM_BOCO)
		adev->mp1_state = PP_MP1_STATE_UNLOAD;

	ret = amdgpu_device_prepare(drm_dev);
	if (ret)
		return ret;
	ret = amdgpu_device_suspend(drm_dev, false);
	if (ret) {
		adev->in_runpm = false;
		if (adev->pm.rpm_mode == AMDGPU_RUNPM_BOCO)
			adev->mp1_state = PP_MP1_STATE_NONE;
		return ret;
	}

	if (adev->pm.rpm_mode == AMDGPU_RUNPM_BOCO)
		adev->mp1_state = PP_MP1_STATE_NONE;

	if (adev->pm.rpm_mode == AMDGPU_RUNPM_PX) {
		/* Only need to handle PCI state in the driver for ATPX
		 * PCI core handles it for _PR3.
		 */
		amdgpu_device_cache_pci_state(pdev);
		pci_disable_device(pdev);
		pci_ignore_hotplug(pdev);
		pci_set_power_state(pdev, PCI_D3cold);
		drm_dev->switch_power_state = DRM_SWITCH_POWER_DYNAMIC_OFF;
	} else if (adev->pm.rpm_mode == AMDGPU_RUNPM_BOCO) {
		/* nothing to do */
	} else if ((adev->pm.rpm_mode == AMDGPU_RUNPM_BACO) ||
			(adev->pm.rpm_mode == AMDGPU_RUNPM_BAMACO)) {
		amdgpu_device_baco_enter(adev);
	}

	dev_dbg(&pdev->dev, "asic/device is runtime suspended\\n");

	return 0;
}
'''

PREFIX = r'''
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#define AMDGPU_MAX_RINGS 1
#define AMDGPU_RUNPM_PX 1
#define AMDGPU_RUNPM_BOCO 2
#define AMDGPU_RUNPM_BACO 3
#define AMDGPU_RUNPM_BAMACO 4
#define DRM_SWITCH_POWER_CHANGING 10
#define DRM_SWITCH_POWER_DYNAMIC_OFF 11
#define PP_MP1_STATE_UNLOAD 20
#define PP_MP1_STATE_NONE 21
#define PCI_D3cold 3
struct device { int unused; };
struct pci_dev { struct device dev; };
struct amdgpu_ring { struct { bool ready; } sched; };
struct amdgpu_device { struct amdgpu_ring *rings[1]; bool in_runpm; int mp1_state; struct { int rpm_mode; } pm; };
struct drm_device { int switch_power_state; };
static struct pci_dev pci;
static struct drm_device drm;
static struct amdgpu_device gpu;
static int check_rc, fence_rc, prepare_rc, suspend_rc, prepares, suspends, transitions;
static struct pci_dev *to_pci_dev(struct device *d) { (void)d; return &pci; }
static struct drm_device *pci_get_drvdata(struct pci_dev *p) { (void)p; return &drm; }
static struct amdgpu_device *drm_to_adev(struct drm_device *d) { (void)d; return &gpu; }
static int amdgpu_pmops_runtime_checks(struct device *d) { (void)d; return check_rc; }
static int amdgpu_fence_wait_empty(struct amdgpu_ring *r) { (void)r; return fence_rc; }
static int amdgpu_device_prepare(struct drm_device *d) { (void)d; ++prepares; assert(gpu.in_runpm); return prepare_rc; }
static int amdgpu_device_suspend(struct drm_device *d, bool n) { (void)d; (void)n; ++suspends; return suspend_rc; }
static void amdgpu_device_cache_pci_state(struct pci_dev *p) { (void)p; ++transitions; }
static void pci_disable_device(struct pci_dev *p) { (void)p; ++transitions; }
static void pci_ignore_hotplug(struct pci_dev *p) { (void)p; ++transitions; }
static void pci_set_power_state(struct pci_dev *p,int s) { (void)p; (void)s; ++transitions; }
static void amdgpu_device_baco_enter(struct amdgpu_device *a) { (void)a; ++transitions; }
#define dev_dbg(...) ((void)0)
'''

SUFFIX = r'''
int main(void) {
    struct amdgpu_ring ring = {.sched = {.ready = true}};
    unsigned cases=0;
    for (int mode=0; mode<5; ++mode)
    for (int old=0; old<2; ++old)
    for (int stage=0; stage<5; ++stage) {
        gpu = (struct amdgpu_device){.rings={&ring}, .in_runpm=old,
                                    .mp1_state=37, .pm={.rpm_mode=mode}};
        drm.switch_power_state=42;
        check_rc=stage==0?-EIO:0;
        fence_rc=stage==1?-EIO:0;
        prepare_rc=stage==2?-EBUSY:0;
        suspend_rc=stage==3?-EIO:0;
        prepares=suspends=transitions=0;
        int rc=amdgpu_pmops_runtime_suspend(&pci.dev);
        if (stage<=2) {
            assert(rc==(stage==0?-EIO:-EBUSY));
            assert(gpu.in_runpm==(bool)old && gpu.mp1_state==37 && drm.switch_power_state==42);
            assert(prepares==(stage==2) && !suspends && !transitions);
        } else if (stage==3) {
            assert(rc==-EIO && prepares==1 && suspends==1 && !transitions);
            assert(!gpu.in_runpm);
            assert(gpu.mp1_state==(mode==2?21:37));
            assert(drm.switch_power_state==(mode==1?10:42));
        } else {
            assert(rc==0 && prepares==1 && suspends==1 && gpu.in_runpm);
            assert(transitions==(mode==1?4:mode==3||mode==4?1:0));
            assert(gpu.mp1_state==(mode==2?21:37));
            assert(drm.switch_power_state==(mode==1?11:42));
        }
        ++cases;
    }
    printf("%u decision cases PASS\n",cases);
}
'''

class RuntimePrepareDisposition(unittest.TestCase):
    def test_native_function(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            p=root/'drivers/gpu/drm/amd/amdgpu/amdgpu_drv.c'
            p.parent.mkdir(parents=True)
            p.write_text(ORIGINAL)
            for flags in (['--check'], []):
                subprocess.run(['git','apply',*flags,str(PATCH)],cwd=root,check=True,timeout=30)
            src=root/'fixture.c'
            src.write_text(PREFIX+p.read_text()+SUFFIX)
            subprocess.run(['cc','-std=gnu11','-Wall','-Wextra','-Werror',str(src),'-o',str(root/'test')],check=True,timeout=30)
            result=subprocess.run([str(root/'test')],check=True,text=True,capture_output=True,timeout=30)
            self.assertIn('50 decision cases PASS',result.stdout)

if __name__=='__main__':
    unittest.main()
