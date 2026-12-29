"""Offline cached-state consumption/status fixture; not a full DM resume."""
from pathlib import Path
import subprocess
import tempfile
import unittest

PATCH = Path(__file__).resolve().parents[1] / 'patches/linux/gfx803-vi-dm-cached-restore-status-candidate.patch'
ORIGINAL = r'''static void dm_destroy_cached_state(struct amdgpu_device *adev)
{
	struct amdgpu_display_manager *dm = &adev->dm;
	struct drm_device *ddev = adev_to_drm(adev);
	struct dm_plane_state *dm_new_plane_state;
	struct drm_plane_state *new_plane_state;
	struct dm_crtc_state *dm_new_crtc_state;
	struct drm_crtc_state *new_crtc_state;
	struct drm_plane *plane;
	struct drm_crtc *crtc;
	int i;

	if (!dm->cached_state)
		return;

	/* Force mode set in atomic commit */
	for_each_new_crtc_in_state(dm->cached_state, crtc, new_crtc_state, i) {
		new_crtc_state->active_changed = true;
		dm_new_crtc_state = to_dm_crtc_state(new_crtc_state);
		amdgpu_dm_reset_freesync_config_for_crtc(dm_new_crtc_state);
	}

	/*
	 * atomic_check is expected to create the dc states. We need to release
	 * them here, since they were duplicated as part of the suspend
	 * procedure.
	 */
	for_each_new_crtc_in_state(dm->cached_state, crtc, new_crtc_state, i) {
		dm_new_crtc_state = to_dm_crtc_state(new_crtc_state);
		if (dm_new_crtc_state->stream) {
			WARN_ON(kref_read(&dm_new_crtc_state->stream->refcount) > 1);
			dc_stream_release(dm_new_crtc_state->stream);
			dm_new_crtc_state->stream = NULL;
		}
		dm_new_crtc_state->base.color_mgmt_changed = true;
	}

	for_each_new_plane_in_state(dm->cached_state, plane, new_plane_state, i) {
		dm_new_plane_state = to_dm_plane_state(new_plane_state);
		if (dm_new_plane_state->dc_state) {
			WARN_ON(kref_read(&dm_new_plane_state->dc_state->refcount) > 1);
			dc_plane_state_release(dm_new_plane_state->dc_state);
			dm_new_plane_state->dc_state = NULL;
		}
	}

	drm_atomic_helper_resume(ddev, dm->cached_state);

	dm->cached_state = NULL;
}
'''
PREFIX = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <stddef.h>
#define AMDGPU_FAMILY_VI 1
struct drm_device { int unused; };
struct drm_crtc { int unused; };
struct drm_plane { int unused; };
struct resource { int refcount; };
struct drm_crtc_state { bool active_changed, color_mgmt_changed; };
struct drm_plane_state { int unused; };
struct dm_crtc_state { struct drm_crtc_state base; struct resource *stream; };
struct dm_plane_state { struct drm_plane_state base; struct resource *dc_state; };
struct cached { struct dm_crtc_state c; struct dm_plane_state p; int consumed; };
struct amdgpu_display_manager { struct cached *cached_state; };
struct amdgpu_device { struct amdgpu_display_manager dm; struct drm_device drm; int family; bool vf; };
static struct drm_crtc crtc_obj;
static struct drm_plane plane_obj;
static int calls, releases, resets, rc, later;
#define for_each_new_crtc_in_state(s,obj,n,i) for ((i)=0; (i)<1 && ((obj)=&crtc_obj, (n)=&(s)->c.base, (void)(obj), 1); ++(i))
#define for_each_new_plane_in_state(s,obj,n,i) for ((i)=0; (i)<1 && ((obj)=&plane_obj, (n)=&(s)->p.base, (void)(obj), 1); ++(i))
#define to_dm_crtc_state(s) ((struct dm_crtc_state *)(s))
#define to_dm_plane_state(s) ((struct dm_plane_state *)(s))
#define WARN_ON(x) ((void)(x))
#define kref_read(x) (*(x))
static struct drm_device *adev_to_drm(struct amdgpu_device *a) { return &a->drm; }
static void amdgpu_dm_reset_freesync_config_for_crtc(struct dm_crtc_state *c) { (void)c; ++resets; }
static void dc_stream_release(struct resource *r) { assert(r); ++releases; }
static void dc_plane_state_release(struct resource *r) { assert(r); ++releases; }
static int drm_atomic_helper_resume(struct drm_device *d, struct cached *s) {
    (void)d; assert(!s->consumed && !s->c.stream && !s->p.dc_state);
    assert(s->c.base.active_changed && s->c.base.color_mgmt_changed);
    ++calls; ++s->consumed; return rc;
}
static bool amdgpu_sriov_vf(struct amdgpu_device *a) { return a->vf; }
'''
SUFFIX = r'''
int main(void) {
    unsigned cases=0;
    for(int family=0;family<2;++family) for(int vf=0;vf<2;++vf)
    for(int present=0;present<2;++present) for(int mask=0;mask<4;++mask)
    for(int failure=0;failure<3;++failure) {
        struct resource res={1};
        struct cached s={.c={.stream=(mask&1)?&res:NULL},.p={.dc_state=(mask&2)?&res:NULL}};
        struct amdgpu_device a={.dm={.cached_state=present?&s:NULL},.family=family,.vf=vf};
        rc=-failure; calls=releases=resets=later=0;
        assert(fixture_resume(&a)==(family&&!vf&&present?rc:0));
        assert(!a.dm.cached_state && calls==present && s.consumed==present);
        assert(resets==present && releases==present*((!!(mask&1))+(!!(mask&2))) && later==1);
        assert(fixture_resume(&a)==0 && calls==present && later==2);
        ++cases;
    }
    printf("%u cached restore cases PASS\n",cases);
}
'''

class CachedRestore(unittest.TestCase):
    def test_extracted_helper(self):
        patch = PATCH.read_text()
        helper = ORIGINAL
        hunks = patch.split('\n@@ ')[1:]
        self.assertEqual(len(hunks), 5)
        for h in hunks[:3]:
            lines = h.splitlines()[1:]
            old = '\n'.join(l[1:] for l in lines if l.startswith((' ', '-'))) + '\n'
            new = '\n'.join(l[1:] for l in lines if l.startswith((' ', '+'))) + '\n'
            self.assertEqual(helper.count(old), 1)
            helper = helper.replace(old, new)
        assignment = [l[1:] for l in hunks[3].splitlines() if l.startswith('+')]
        ending = [l[1:] for l in hunks[4].splitlines() if l.startswith('+')]
        self.assertEqual(assignment, ['\tr = dm_destroy_cached_state(adev);'])
        self.assertEqual(len(ending), 2)
        fixture = '\nstatic int fixture_resume(struct amdgpu_device *adev) {\n\tint r;\n'
        fixture += '\n'.join(assignment) + '\n\t++later;\n' + '\n'.join(ending) + '\n\treturn 0;\n}\n'
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / 'fixture.c'; exe = Path(td) / 'fixture'
            src.write_text(PREFIX + helper + fixture + SUFFIX)
            subprocess.run(['cc','-std=gnu11','-Wall','-Wextra','-Werror',str(src),'-o',str(exe)], check=True,timeout=30)
            result = subprocess.run([str(exe)],check=True,capture_output=True,text=True,timeout=30)
            self.assertEqual(result.stdout.strip(),'96 cached restore cases PASS')

if __name__ == '__main__':
    unittest.main()
