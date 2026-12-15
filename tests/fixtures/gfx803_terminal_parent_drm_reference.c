#include <assert.h>
#include <stdbool.h>
#include <errno.h>
#include <stdio.h>
struct drm_device;
struct device { struct drm_device *original; bool action; };
struct drm_device { struct device *dev; int refs; };
struct amdgpu_device { struct drm_device drm; bool terminal_drm_ref_retained; };
#define THIS_MODULE 1
#define adev_to_drm(adev) (&(adev)->drm)
static bool module_live;
static int module_refs, remove_calls, release_calls;
static bool try_module_get(int module) { assert(module == THIS_MODULE); if (!module_live) return false; ++module_refs; return true; }
static void module_put(int module) { assert(module == THIS_MODULE && module_refs > 0); --module_refs; }
static void devm_drm_dev_init_release(void *data) { struct drm_device *d = data; --d->refs; ++release_calls; }
static int devm_remove_action_nowarn(struct device *dev, void (*action)(void *), void *data)
{
    ++remove_calls;
    assert(action == devm_drm_dev_init_release);
    if (!dev->action || dev->original != data) return -ENOENT;
    dev->action = false;
    return 0;
}
#include "helper.inc"
#include "leaf.inc"
int main(void)
{
    for (int mode=0; mode<4; ++mode) {
        struct device p = {0};
        struct amdgpu_device a = {.drm={.dev=&p,.refs=1}};
        struct drm_device other = {.dev=&p,.refs=1};
        p.original = mode == 3 ? &other : &a.drm;
        p.action = mode != 2;
        module_live = mode != 1;
        module_refs = remove_calls = release_calls = 0;
        int ret = amdgpu_terminal_retain_drm_ref(&a);
        assert(ret == (mode==0 ? 0 : mode==1 ? -ENODEV : -ENOENT));
        assert(a.terminal_drm_ref_retained == (mode==0));
        assert(module_refs == (mode==0));
        assert(remove_calls == (mode!=1));
        assert(a.drm.refs==1 && !release_calls);
        if (mode==0) {
            assert(!p.action);
            assert(!amdgpu_terminal_retain_drm_ref(&a));
            assert(module_refs==1 && remove_calls==1);
        } else {
            assert(p.action == (mode!=2));
        }
        if (p.action) devm_drm_dev_init_release(p.original);
        assert(a.drm.refs==(mode==1?0:1));
    }
    puts("4 transfer dispositions plus idempotence passed");
}
