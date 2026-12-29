"""Compile the exact candidate leaf against CPU-only fence/hash stubs.
No kernel, GPU, DMA or device operation is performed.
"""
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PATCH = ROOT / 'patches/linux/gfx803-checked-sync-exact-clone-candidate.patch'
PREAMBLE = r'''
#include <assert.h>
#include <errno.h>
#include <stddef.h>
#include <stdlib.h>
#include <stdio.h>
#define GFP_KERNEL 0
#define N 4
struct dma_fence { unsigned context; int status, refs; };
struct amdgpu_sync_entry { struct amdgpu_sync_entry *node; struct dma_fence *fence; };
struct amdgpu_sync { struct amdgpu_sync_entry *fences[N]; };
static int alloc_left, live;
static void *amdgpu_sync_slab;
static void *kmem_cache_alloc(void *slab, int flags) {
    (void)slab; (void)flags;
    if (!alloc_left) return NULL;
    --alloc_left; ++live;
    void *p = calloc(1, sizeof(struct amdgpu_sync_entry)); assert(p); return p;
}
static struct dma_fence *dma_fence_get(struct dma_fence *f) { ++f->refs; return f; }
#define hash_for_each(t,i,e,member) for ((i)=0;(i)<N;++(i)) for ((e)=(t)[i];(e);(e)=(e)->member)
#define hash_add(t,p,key) do { struct amdgpu_sync_entry *x=(void *)((char *)(p)-offsetof(struct amdgpu_sync_entry,node)); x->node=(t)[(key)%N]; (t)[(key)%N]=x; } while(0)
static int hash_empty(struct amdgpu_sync_entry **t) { for(int i=0;i<N;i++) if(t[i]) return 0; return 1; }
static void amdgpu_sync_free(struct amdgpu_sync *s) {
    for(int i=0;i<N;i++) while(s->fences[i]) {
        struct amdgpu_sync_entry *e=s->fences[i]; s->fences[i]=e->node;
        --e->fence->refs; --live; free(e);
    }
}
/* Model the ordinary scheduling collector's signaled-entry reuse. */
static int amdgpu_sync_fence(struct amdgpu_sync *s, struct dma_fence *f, int flags) {
    for(struct amdgpu_sync_entry *e=s->fences[f->context%N];e;e=e->node) {
        if(e->fence->status || e->fence->context==f->context) {
            --e->fence->refs; e->fence=dma_fence_get(f); return 0;
        }
    }
    struct amdgpu_sync_entry *e=kmem_cache_alloc(amdgpu_sync_slab,flags);
    if(!e) return -ENOMEM;
    e->fence=dma_fence_get(f); hash_add(s->fences,&e->node,f->context); return 0;
}
static int count(struct amdgpu_sync *s, struct dma_fence *f) {
    int i,n=0; struct amdgpu_sync_entry *e;
    hash_for_each(s->fences,i,e,node) if(!f || e->fence==f) ++n;
    return n;
}
static void add_exact(struct amdgpu_sync *s, struct dma_fence *f) {
    struct amdgpu_sync_entry *e=kmem_cache_alloc(amdgpu_sync_slab,0); assert(e);
    e->fence=dma_fence_get(f); hash_add(s->fences,&e->node,f->context);
}
'''
DRIVER = r'''
int main(void) {
    unsigned checks=0;
    /* All status combinations; same bucket and same/different contexts;
       test every possible allocation failure boundary. */
    for(int a=-1;a<=1;a++) for(int b=-1;b<=1;b++) for(int c=-1;c<=1;c++)
    for(unsigned k=0;k<3;k++) for(int limit=0;limit<=3;limit++) {
        struct dma_fence f[3]={{0,a,1},{k?4:0,b,1},{k==2?8:1,c,1}};
        struct amdgpu_sync src={0},dst={0};
        alloc_left=3; for(int j=0;j<3;j++) add_exact(&src,&f[j]);
        alloc_left=limit;
        int rc=amdgpu_sync_clone_checked(&src,&dst);
        assert(rc==(limit==3?0:-ENOMEM));
        assert(count(&src,NULL)==3);
        for(int j=0;j<3;j++) {
            assert(count(&src,&f[j])==1);
            assert(count(&dst,&f[j])==(limit==3));
            assert(f[j].refs==(limit==3?3:2));
        }
        assert(count(&dst,NULL)==(limit==3?3:0));
        amdgpu_sync_free(&dst); amdgpu_sync_free(&src);
        assert(live==0); for(int j=0;j<3;j++) assert(f[j].refs==1);
        ++checks;
    }
    struct dma_fence f={0,-1,1},g={4,1,1};
    struct amdgpu_sync src={0},dst={0};
    alloc_left=4; add_exact(&src,&g); add_exact(&src,&f);
    assert(old_clone(&src,&dst)==0 && count(&dst,NULL)==1);
    amdgpu_sync_free(&dst);
    alloc_left=4; add_exact(&dst,&g);
    assert(amdgpu_sync_clone_checked(&src,&dst)==-EINVAL);
    assert(count(&dst,&g)==1 && count(&src,NULL)==2);
    assert(amdgpu_sync_clone_checked(&src,&src)==-EINVAL);
    amdgpu_sync_free(&dst); amdgpu_sync_free(&src);
    assert(live==0 && f.refs==1 && g.refs==1);
    struct amdgpu_sync empty={0},fresh={0};
    assert(amdgpu_sync_clone_checked(&empty,&fresh)==0);
    assert(amdgpu_sync_clone_checked(&empty,&empty)==-EINVAL);
    printf("%u exhaustive stub cases and 5 boundary controls passed\n",checks);
    return 0;
}
'''


def bodies():
    hunk = PATCH.read_text().split('@@\n', 1)[1].splitlines()
    old = '\n'.join(x[1:] for x in hunk if x.startswith((' ', '-')))
    new = '\n'.join(x[1:] for x in hunk if x.startswith((' ', '+')))
    return old, new


class ExactClone(unittest.TestCase):
    def test_compiled_leaf(self):
        old, new = bodies()
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d)
            (p/'test.c').write_text(PREAMBLE + old.replace('amdgpu_sync_clone_checked(', 'old_clone(', 1) + '\n' + new + '\n' + DRIVER)
            subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror',str(p/'test.c'),'-o',str(p/'test')],check=True,timeout=30)
            result=subprocess.check_output([str(p/'test')],text=True,timeout=30)
            self.assertIn('324 exhaustive stub cases and 5 boundary controls passed',result)
            print(result,end='')


if __name__ == '__main__': unittest.main()
