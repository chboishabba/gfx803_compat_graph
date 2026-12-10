"""Offline extracted phase-one restoration fixture; no hardware access."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / 'patches/linux/gfx803-vi-phase1-unwind-status-candidate.patch'
ORIGINAL = r'''static int amdgpu_device_ip_suspend_phase1(struct amdgpu_device *adev)
{
	int i, r, rec;

	amdgpu_device_set_pg_state(adev, AMD_PG_STATE_UNGATE);
	amdgpu_device_set_cg_state(adev, AMD_CG_STATE_UNGATE);

	/*
	 * Per PMFW team's suggestion, driver needs to handle gfxoff
	 * and df cstate features disablement for gpu reset(e.g. Mode1Reset)
	 * scenario. Add the missing df cstate disablement here.
	 */
	if (amdgpu_dpm_set_df_cstate(adev, DF_CSTATE_DISALLOW))
		dev_warn(adev->dev, "Failed to disallow df cstate");

	for (i = adev->num_ip_blocks - 1; i >= 0; i--) {
		if (!adev->ip_blocks[i].status.valid)
			continue;

		/* displays are handled separately */
		if (adev->ip_blocks[i].version->type != AMD_IP_BLOCK_TYPE_DCE)
			continue;

		r = amdgpu_ip_block_suspend(&adev->ip_blocks[i]);
		if (r)
			goto unwind;
	}

	return 0;
unwind:
	rec = amdgpu_device_ip_resume_phase3(adev);
	if (rec)
		dev_err(adev->dev,
			"amdgpu_device_ip_resume_phase3 failed during unwind: %d\n",
			rec);

	amdgpu_dpm_set_df_cstate(adev, DF_CSTATE_ALLOW);

	amdgpu_device_set_pg_state(adev, AMD_PG_STATE_GATE);
	amdgpu_device_set_cg_state(adev, AMD_CG_STATE_GATE);

	return r;
}
'''
PREFIX = r'''
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#define AMDGPU_FAMILY_VI 1
#define AMD_IP_BLOCK_TYPE_DCE 2
#define AMD_PG_STATE_UNGATE 0
#define AMD_PG_STATE_GATE 1
#define AMD_CG_STATE_UNGATE 0
#define AMD_CG_STATE_GATE 1
#define DF_CSTATE_DISALLOW 0
#define DF_CSTATE_ALLOW 1
#define dev_warn(...) ((void)0)
#define dev_err(...) ((void)0)
struct version { int type; };
struct block { struct { bool valid; } status; struct version *version; };
struct amdgpu_device { int family, num_ip_blocks; bool vf; struct block ip_blocks[1]; };
static int outcomes[4], stop, order[4], count;
static int record(int i) { assert(count < 4); order[count++] = i; return outcomes[i]; }
static int amdgpu_device_ip_resume_phase3(struct amdgpu_device *a) { (void)a; return record(0); }
static int amdgpu_dpm_set_df_cstate(struct amdgpu_device *a,int s) { (void)a; return s?record(1):0; }
static int amdgpu_device_set_pg_state(struct amdgpu_device *a,int s) { (void)a; return s?record(2):0; }
static int amdgpu_device_set_cg_state(struct amdgpu_device *a,int s) { (void)a; return s?record(3):0; }
static int amdgpu_ip_block_suspend(struct block *b) { (void)b; return stop; }
static bool amdgpu_sriov_vf(struct amdgpu_device *a) { return a->vf; }
'''
SUFFIX = r'''
int main(void) {
    int cases=0;
    struct version v={AMDGPU_IP_BLOCK_TYPE_DCE};
    for(int family=0;family<2;++family) for(int vf=0;vf<2;++vf)
    for(int s=0;s<4;++s) for(int mask=0;mask<16;++mask) {
        const int errors[]={0,-EBUSY,-EAGAIN,-EINVAL};
        struct amdgpu_device a={.family=family,.vf=vf,.num_ip_blocks=1,.ip_blocks={{{true},&v}}};
        stop=errors[s]; count=0;
        for(int i=0;i<4;++i) outcomes[i]=(mask&(1<<i))?-EINVAL:0;
        int r=amdgpu_device_ip_suspend_phase1(&a);
        assert(count==(stop?4:0));
        for(int i=0;i<count;++i) assert(order[i]==i);
        assert(r==(stop&&mask&&family==AMDGPU_FAMILY_VI&&!vf?-EIO:stop));
        ++cases;
    }
    printf("%d restoration cases PASS\n",cases);
}
'''

class PhaseOneRestore(unittest.TestCase):
    def test_exact_function(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            p=root/'drivers/gpu/drm/amd/amdgpu/amdgpu_device.c'
            p.parent.mkdir(parents=True)
            p.write_text(ORIGINAL)
            for flags in (['--check'], []):
                subprocess.run(['git','apply',*flags,str(PATCH)],cwd=root,check=True,timeout=30)
            src=root/'fixture.c'; exe=root/'fixture'
            src.write_text(PREFIX+p.read_text()+SUFFIX)
            subprocess.run(['cc','-std=gnu11','-Wall','-Wextra','-Werror',str(src),'-o',str(exe)],check=True,timeout=30)
            result=subprocess.run([str(exe)],check=True,capture_output=True,text=True,timeout=30)
            self.assertEqual(result.stdout.strip(),'256 restoration cases PASS')

if __name__=='__main__':
    unittest.main()
