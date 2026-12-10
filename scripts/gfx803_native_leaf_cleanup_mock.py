#!/usr/bin/env python3
"""Compile original and refactored leaf bodies from the excluded patch; CPU-only."""
import re, tempfile, subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
patch=root/'patches/linux/gfx803-native-leaf-cleanup-boundaries-candidate.patch'
sections=patch.read_text().split('diff --git ')[1:]
old=[];new=[]
for section in sections:
 rows=section.split('\n'); start=next(i for i,r in enumerate(rows) if r.startswith('@@ ')); rows=rows[start+1:]; rows=[r for r in rows if r and r[0] in ' +-'];old.append('\n'.join(r[1:] for r in rows if r[0]!='+'));new.append('\n'.join(r[1:] for r in rows if r[0]!='-'))
def fn(s,n):
 return re.search(r'^(?:static )?(?:int|void) '+n+r'\([^;]*?\n\{[\s\S]*?^\}',s,re.M)[0]
bodies='\n'.join([fn(old[0],'stop_cpsch').replace('stop_cpsch(', 'old_stop_cpsch(',1),fn(new[0],'stop_cpsch_release_scheduler_locked'),fn(new[0],'stop_cpsch'),fn(old[1],'amdgpu_fence_driver_hw_fini').replace('amdgpu_fence_driver_hw_fini(', 'old_amdgpu_fence_driver_hw_fini(',1),fn(new[1],'amdgpu_fence_ring_hw_fini_legacy'),fn(new[1],'amdgpu_fence_driver_hw_fini')])
header=r'''
#include <stdio.h>
#include <stdbool.h>
#include <errno.h>
#include <assert.h>
#include <string.h>
#define READ_ONCE(x) (x)
#define KFD_UNMAP_QUEUES_FILTER_ALL_QUEUES 1
#define USE_DEFAULT_GRACE_PERIOD 0
#define AMDGPU_MAX_RINGS 3
#define adev_to_drm(a) (a)
struct resources {bool enable_mes;}; struct kfd {struct resources shared_resources;bool gtt_retirement_uncertain;}; struct node {struct kfd *kfd;};struct device_queue_manager {struct node *dev;bool sched_running;int packet_mgr, fence_mem;int *detect_hang_info,*hung_db_array,*hqd_info;};
struct amdgpu_ring {struct {bool initialized;int *irq_src;int irq_type;int fallback_timer;} fence_drv;int id;};struct amdgpu_device {struct amdgpu_ring *rings[3];};
static int seq[128],len,locked,stop_error,wait_error,unplug_call,unplug_after;static bool set_uncertain,restore_irq;
static void event(int x){assert(len<128);seq[len++]=x;}
static void dqm_lock(struct device_queue_manager *d){(void)d;assert(!locked);locked=1;event(1);}static void dqm_unlock(struct device_queue_manager*d){(void)d;assert(locked);event(2);locked=0;}
static int unmap_queues_cpsch(struct device_queue_manager*d,int f,int a,int b,bool r){(void)f;(void)a;(void)b;(void)r;assert(locked);event(3);if(set_uncertain)d->dev->kfd->gtt_retirement_uncertain=true;return stop_error;}
static int remove_all_kfd_queues_mes(struct device_queue_manager*d){assert(locked);event(4);if(set_uncertain)d->dev->kfd->gtt_retirement_uncertain=true;return stop_error;}
static void pm_release_ib(int*p){(void)p;assert(locked);event(5);}static void kfd_gtt_sa_free(struct node*n,int a){(void)n;(void)a;assert(locked);event(6);}static void pm_uninit(int*p){(void)p;assert(locked);event(7);}static void kfree(int*p){assert(locked);event(8+(p!=NULL));}
static bool drm_dev_is_unplugged(struct amdgpu_device*a){(void)a;event(20);return unplug_call++>=unplug_after;}
static int amdgpu_fence_wait_empty(struct amdgpu_ring*r){event(30+r->id);return wait_error;}
static void amdgpu_fence_driver_force_completion(struct amdgpu_ring*r,void*f){(void)f;event(40+r->id);}static bool amdgpu_fence_need_ring_interrupt_restore(struct amdgpu_ring*r){event(50+r->id);return restore_irq;}static void amdgpu_irq_put(struct amdgpu_device*a,int*p,int t){(void)a;(void)p;event(60+t);}static void timer_delete_sync(int*t){event(70+*t);}
'''
main=r'''
struct result {int rc,len,seq[128];bool running,uncertain,cleared;};
static struct result run_stop(bool newer,bool mes,bool running,bool uncertain){int fake=1;struct kfd k={{mes},uncertain};struct node n={&k};struct device_queue_manager d={.dev=&n,.sched_running=running,.detect_hang_info=&fake,.hung_db_array=&fake,.hqd_info=&fake};len=locked=0;memset(seq,0,sizeof(seq));int rc=(newer?stop_cpsch:old_stop_cpsch)(&d);assert(!locked);struct result r={.rc=rc,.len=len,.running=d.sched_running,.uncertain=k.gtt_retirement_uncertain,.cleared=!d.detect_hang_info};memcpy(r.seq,seq,sizeof(seq));return r;}
static struct result run_fence(bool newer,unsigned flags){int irq=1;struct amdgpu_ring rings[3];struct amdgpu_device d={0};for(int i=0;i<3;i++){rings[i]=(struct amdgpu_ring){.fence_drv={!!(flags&(1<<(3+i))),(flags&(1<<(6+i)))?&irq:NULL,i,i},.id=i};d.rings[i]=(flags&(1<<i))?&rings[i]:NULL;}len=unplug_call=0;memset(seq,0,sizeof(seq));(newer?amdgpu_fence_driver_hw_fini:old_amdgpu_fence_driver_hw_fini)(&d);struct result r={.len=len};memcpy(r.seq,seq,sizeof(seq));return r;}
static void equal(struct result a,struct result b){assert(a.rc==b.rc&&a.len==b.len&&!memcmp(a.seq,b.seq,sizeof(a.seq))&&a.running==b.running&&a.uncertain==b.uncertain&&a.cleared==b.cleared);}
int main(void){int errs[]={0,-EIO,-ETIMEDOUT};unsigned stops=0,fences=0;for(int flags=0;flags<16;flags++)for(int e=0;e<3;e++){stop_error=errs[e];set_uncertain=!!(flags&8);equal(run_stop(false,flags&1,flags&2,flags&4),run_stop(true,flags&1,flags&2,flags&4));stops++;}for(unsigned flags=0;flags<512;flags++)for(int u=0;u<=6;u++)for(int e=0;e<3;e++)for(int r=0;r<2;r++){unplug_after=u;wait_error=errs[e];restore_irq=r;equal(run_fence(false,flags),run_fence(true,flags));fences++;}printf("%u stop and %u fence cases PASS\n",stops,fences);}
'''
with tempfile.TemporaryDirectory() as td:
 p=Path(td)/'test.c';p.write_text(header+bodies+'\n'+main);exe=Path(td)/'test';subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-pedantic',str(p),'-o',str(exe)],check=True,timeout=30);subprocess.run([str(exe)],check=True,timeout=10)
