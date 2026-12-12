"""Offline candidate stage selection, not native or physical qualification."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from test_gfx803_vi_phase1_unwind_status import ORIGINAL

ROOT = Path(__file__).resolve().parents[1]
PATCHES = ROOT / 'patches/linux'
PREFIX = r'''
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#define AMDGPU_MAX_IP_NUM 3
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
struct funcs { bool suspend, resume; };
struct version { int type; struct funcs *funcs; };
struct block { struct { bool valid, hw; } status; struct version *version; int id; };
struct amdgpu_device { int family, num_ip_blocks; bool vf; struct block ip_blocks[3]; };
static int stop_fail, resume_fail, stops[3], restores[3], ns, nr, legacy, gates;
static int amdgpu_dpm_set_df_cstate(struct amdgpu_device *a,int s) { (void)a; gates+=s; return 0; }
static int amdgpu_device_set_pg_state(struct amdgpu_device *a,int s) { (void)a; gates+=s; return 0; }
static int amdgpu_device_set_cg_state(struct amdgpu_device *a,int s) { (void)a; gates+=s; return 0; }
static int amdgpu_ip_block_suspend(struct block *b) {
    stops[ns++]=b->id;
    if (b->version->funcs->suspend && b->id==stop_fail) return -EBUSY;
    b->status.hw=false; return 0;
}
static int amdgpu_ip_block_resume(struct block *b) {
    restores[nr++]=b->id;
    if (b->version->funcs->resume && b->id==resume_fail) return -EINVAL;
    b->status.hw=true; return 0;
}
static int amdgpu_device_ip_resume_phase3(struct amdgpu_device *a) {
    ++legacy;
    for(int i=0;i<a->num_ip_blocks;++i) {
        struct block *b=&a->ip_blocks[i];
        if(b->status.valid&&!b->status.hw&&b->version->type==AMD_IP_BLOCK_TYPE_DCE) {
            int r=amdgpu_ip_block_resume(b); if(r)return r;
        }
    }
    return 0;
}
static bool amdgpu_sriov_vf(struct amdgpu_device *a) { return a->vf; }
'''
SUFFIX = r'''
int main(void) {
    unsigned cases=0;
    for(int family=0;family<2;++family) for(int vf=0;vf<2;++vf)
    for(int active=0;active<8;++active) for(int eligible=0;eligible<8;++eligible)
    for(int suspend=0;suspend<8;++suspend) for(int resume=0;resume<8;++resume)
    for(int failure=-1;failure<3;++failure) for(int restart=-1;restart<3;++restart) {
        struct funcs fs[3]; struct version vs[3];
        struct amdgpu_device a={.family=family,.vf=vf,.num_ip_blocks=3};
        for(int i=0;i<3;++i) {
            fs[i]=(struct funcs){!!(suspend&(1<<i)),!!(resume&(1<<i))};
            vs[i]=(struct version){AMD_IP_BLOCK_TYPE_DCE,&fs[i]};
            a.ip_blocks[i]=(struct block){{!!(eligible&(1<<i)),!!(active&(1<<i))},&vs[i],i};
        }
        stop_fail=failure; resume_fail=restart; ns=nr=legacy=gates=0;
        int actual=amdgpu_device_ip_suspend_phase1(&a);
        int fails=failure>=0 && (eligible&suspend&(1<<failure));
        int covered=family==AMDGPU_FAMILY_VI&&!vf;
        assert(actual==(fails?(covered?-EIO:-EBUSY):0));
        assert(gates==(fails?3:0));
        assert(legacy==(fails&&!covered));
        int j=0;
        for(int i=2;i>=0;--i) {
            if(!(eligible&(1<<i)))continue;
            assert(j<ns&&stops[j++]==i);
            if(fails&&i==failure)break;
        }
        assert(j==ns);
        if(fails&&covered) {
            j=0;
            for(int i=failure+1;i<3;++i) {
                if(!(eligible&active&suspend&(1<<i)))continue;
                if(!(resume&(1<<i)))break;
                assert(j<nr&&restores[j++]==i);
                if(i==restart)break;
            }
            assert(j==nr);
        } else if(!fails) assert(nr==0);
        ++cases;
    }
    printf("%u stage selection cases PASS\n",cases);
}
'''
class StageUnwind(unittest.TestCase):
    def test_composed_candidate(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            p=root/'drivers/gpu/drm/amd/amdgpu/amdgpu_device.c'
            p.parent.mkdir(parents=True)
            p.write_text(ORIGINAL)
            for name in ('gfx803-vi-phase1-unwind-status-candidate.patch',
                         'gfx803-vi-phase1-stage-unwind-candidate.patch'):
                for flags in (['--check'], []):
                    subprocess.run(['git','apply',*flags,str(PATCHES/name)],cwd=root,check=True,timeout=30)
            src=root/'fixture.c'; exe=root/'fixture'
            src.write_text(PREFIX+p.read_text()+SUFFIX)
            subprocess.run(['cc','-std=gnu11','-Wall','-Wextra','-Werror',str(src),'-o',str(exe)],check=True,timeout=30)
            result=subprocess.run([str(exe)],check=True,capture_output=True,text=True,timeout=30)
            self.assertEqual(result.stdout.strip(),'262144 stage selection cases PASS')

if __name__=='__main__':
    unittest.main()
