"""Compile only the candidate's control flow against CPU-only stubs."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-polaris-baco-checked-transition-candidate.patch"

class PolarisBacoTest(unittest.TestCase):
    def test_exact_helpers(self):
        patch = PATCH.read_text()
        section = patch.split("diff --git a/drivers/gpu/drm/amd/pm/powerplay/hwmgr/polaris_baco.c",1)[1]
        added = "\n".join(l[1:] for l in section.splitlines()
                          if l.startswith("+") and not l.startswith("+++"))
        prefix = r"""
#include <stdbool.h>
#include <stdint.h>
#include <errno.h>
#include <assert.h>
#include <stdio.h>
typedef uint32_t u32;
#define U32_MAX UINT32_MAX
#define READ_ONCE(v) (v)
#define WRITE_ONCE(v,x) ((v)=(x))
#define ARRAY_SIZE(a) (sizeof(a)/sizeof((a)[0]))
#define BACO_CNTL__BACO_MODE_MASK 64u
#define mmBACO_CNTL 0
#define CHIP_VEGAM 1
struct amdgpu_device { int polaris_baco_error; u32 reg; };
struct pp_hwmgr { void *adev; int chip_id; };
enum BACO_STATE { BACO_STATE_OUT, BACO_STATE_IN };
#define RREG32(r) ((void)(r), adev->reg)
static int calls, fail_at, sleeps, post_bad;
static const int gpio_tbl[]={1},enable_fb_req_rej_tbl[]={2},use_bclk_tbl[]={3},turn_off_plls_tbl[]={4},clk_req_b_tbl[]={5},enter_baco_tbl[]={6},exit_baco_tbl[]={7},clean_baco_tbl[]={8},use_bclk_tbl_vg[]={9},turn_off_plls_tbl_vg[]={10};
static int seen[16];
static bool baco_program_registers(struct pp_hwmgr *hwmgr,const int *tbl,unsigned n) {
    struct amdgpu_device *adev=hwmgr->adev; assert(n==1); seen[calls++]=*tbl;
    if (calls==fail_at) return false;
    if (*tbl==6 && !post_bad) adev->reg=64;
    if (*tbl==7 && !post_bad) adev->reg=0;
    if (post_bad==2 && (*tbl==6 || *tbl==7)) adev->reg=U32_MAX;
    return true;
}
static void msleep(unsigned n) { assert(n==20); sleeps++; }
"""
        tail = r"""
static void init(struct amdgpu_device *adev,struct pp_hwmgr *h,int chip,u32 reg) {
    *adev=(struct amdgpu_device){.reg=reg}; *h=(struct pp_hwmgr){adev,chip};
    calls=fail_at=sleeps=post_bad=0;
}
int main(void) {
    struct amdgpu_device adev; struct pp_hwmgr h;
    int count=0;
    for (int chip=0;chip<2;chip++) {
        for (int f=1;f<=6;f++) {
            init(&adev,&h,chip,0); fail_at=f;
            assert(polaris_baco_set_state(&h,BACO_STATE_IN)==-EIO && calls==f && adev.polaris_baco_error==-EIO);
            fail_at=0; assert(polaris_baco_set_state(&h,BACO_STATE_IN)==-EIO && calls==f); count++;
        }
        init(&adev,&h,chip,0); assert(polaris_baco_set_state(&h,BACO_STATE_IN)==0 && calls==6 && seen[2]==(chip?9:3) && seen[3]==(chip?10:4)); count++;
    }
    for(int f=1;f<=2;f++) { init(&adev,&h,0,64); fail_at=f; assert(polaris_baco_set_state(&h,BACO_STATE_OUT)==-EIO && calls==f && sleeps==1); assert(polaris_baco_set_state(&h,BACO_STATE_OUT)==-EIO && calls==f); count++; }
    init(&adev,&h,0,64); assert(polaris_baco_set_state(&h,BACO_STATE_OUT)==0 && calls==2 && sleeps==1); count++;
    init(&adev,&h,0,64); assert(polaris_baco_set_state(&h,BACO_STATE_IN)==0 && !calls); count++;
    init(&adev,&h,0,U32_MAX); assert(polaris_baco_set_state(&h,BACO_STATE_IN)==-EIO && !calls); count++;
    init(&adev,&h,0,0); post_bad=1; assert(polaris_baco_set_state(&h,BACO_STATE_IN)==-EIO && calls==6); count++;
    init(&adev,&h,0,0); post_bad=2; assert(polaris_baco_set_state(&h,BACO_STATE_IN)==-EIO && calls==6); count++;
    init(&adev,&h,0,0); assert(polaris_baco_set_state(&h,3)==-EINVAL && !calls && !adev.polaris_baco_error); count++;
    printf("%d BACO isolated decision scenarios PASS\n",count);
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp)/"baco.c", Path(tmp)/"baco"
            src.write_text(prefix + added + "\n" + tail)
            subprocess.run(["cc","-std=c11","-O1","-Wall","-Wextra","-Werror",
                            str(src),"-o",str(exe)], check=True, timeout=30)
            result = subprocess.run([str(exe)], check=True, timeout=30,
                                    text=True, capture_output=True)
            self.assertIn("22 BACO isolated decision scenarios PASS", result.stdout)

if __name__ == "__main__":
    unittest.main()
