#!/usr/bin/env python3
"""Compile the exact excluded FMM release leaf with stubbed dependencies."""
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/rocr/gfx803-fmm-retirement-transaction-candidate.patch"
HARNESS = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <errno.h>
#include <string.h>
typedef struct { int fd; } HsaKFDContext;
typedef struct { bool locked; } manageable_aperture_t;
typedef struct { int retirement_error; bool userptr; uint32_t registration_count,handle_num; uint64_t handles[3]; void *start; uint64_t size; } vm_object_t;
struct kfd_ioctl_free_memory_of_gpu_args { uint64_t handle; };
#define AMDKFD_IOC_FREE_MEMORY_OF_GPU 1
static manageable_aperture_t *owner;
static unsigned attempted, freed, removed, released;
static uint64_t calls[3];
static int fail_index,fail_errno;
static int hsakmt_ioctl(int fd,int cmd,void *ptr) { (void)fd; assert(cmd==1 && owner->locked && attempted<3); struct kfd_ioctl_free_memory_of_gpu_args *a=ptr; calls[attempted]=a->handle; if ((int)attempted++==fail_index) { errno=fail_errno; return -1; } freed++; return 0; }
static void aperture_release_area(manageable_aperture_t *a,void *start,uint64_t size) { (void)start;(void)size;assert(a==owner&&a->locked&&!released&&!removed);released++; }
static void vm_remove_object(manageable_aperture_t *a,vm_object_t *o) { assert(a==owner&&a->locked&&released==1&&!removed); for(unsigned i=0;i<o->handle_num;i++)assert(o->handles[i]==0);removed++; }
#include "release.c"
int main(void){unsigned cases=0; HsaKFDContext ctx={0}; manageable_aperture_t a={true}; owner=&a;
for(unsigned mask=0;mask<8;mask++)for(unsigned n=0;n<=3;n++)for(int u=0;u<2;u++)for(unsigned reg=0;reg<4;reg++)for(int sticky=0;sticky<2;sticky++)for(int fi=-1;fi<3;fi++)for(int fe=0;fe<2;fe++){
 vm_object_t o={.retirement_error=sticky?-EBUSY:0,.userptr=u,.registration_count=reg,.handle_num=n}; for(unsigned i=0;i<3;i++)o.handles[i]=(mask&(1u<<i))?i+10:0;
 vm_object_t before=o; attempted=freed=removed=released=0;memset(calls,0,sizeof(calls));fail_index=fi;fail_errno=fe?EIO:0;
 int r=fmm_release_locked(&ctx,&o,&a); unsigned count=0;for(unsigned i=0;i<n;i++) count+=before.handles[i]!=0;
 if(sticky||(u&&reg!=1)){assert(attempted==0&&released==0&&removed==0);assert(r==(sticky?-EBUSY:(reg?0:-EINVAL)));assert(o.registration_count==reg-(!sticky&&u&&reg>1));assert(!memcmp(o.handles,before.handles,sizeof(o.handles)));}
 else if(fi>=0&&(unsigned)fi<count){assert(r==-EIO&&o.retirement_error==-EIO&&attempted==(unsigned)fi+1&&freed==(unsigned)fi&&!released&&!removed);unsigned j=0;for(unsigned i=0;i<n;i++){if(before.handles[i]){assert(o.handles[i]==(j<(unsigned)fi?0:before.handles[i]));j++;}} unsigned saved=attempted;assert(fmm_release_locked(&ctx,&o,&a)==-EIO&&attempted==saved&&!released&&!removed);}
 else {assert(!r&&attempted==count&&freed==count&&released==1&&removed==1);}
 cases++;
}
assert(fmm_release_locked(&ctx,NULL,&a)==-EINVAL);printf("%u FMM leaf stub cases PASS\n",cases);return 0;}
'''


def main():
    source = PATCH.read_text()
    hunks = re.split(r"^@@ .*?$", source, flags=re.M)[1:]
    matches = []
    for hunk in hunks:
        post = "\n".join(row[1:] for row in hunk.splitlines()
                         if row.startswith((" ", "+")))
        match = re.search(r"^static int fmm_release_locked\([^;]*?\n\{[\s\S]*?^\}", post, re.M)
        if match:
            matches.append(match[0] + "\n")
    assert len(matches) == 1
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "release.c").write_text(matches[0])
        (root / "fixture.c").write_text(HARNESS.lstrip("\n"))
        exe = root / "fixture"
        subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                        "-pedantic", "-O2", str(root / "fixture.c"),
                        "-o", str(exe)], check=True, timeout=30)
        subprocess.run([str(exe)], check=True, timeout=10)


if __name__ == "__main__":
    main()
