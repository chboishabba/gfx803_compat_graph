#include <assert.h>
#include <stdbool.h>
#include <errno.h>
#include <stdio.h>
struct ttm_device { bool pending; int clear_error; };
struct amdgpu_device { int terminal_parent_error; bool kfd_debt; struct { bool initialized; struct ttm_device bdev; } mman; };
static int clear_calls, dummy_calls;
#define READ_ONCE(x) (x)
static void cmpxchg(int *p, int old, int new) { if (*p == old) *p = new; }
static bool amdgpu_amdkfd_terminal_dma_needed(struct amdgpu_device *a) { return a->kfd_debt; }
static bool ttm_device_owned_resv_pending(struct ttm_device *d) { return d->pending; }
static int ttm_device_clear_dma_mappings_checked(struct ttm_device *d) { ++clear_calls; return d->clear_error; }
static void amdgpu_gart_dummy_page_fini(struct amdgpu_device *a) { assert(!a->terminal_parent_error); ++dummy_calls; }
#include "leaf.inc"
int main(void) {
    const int errors[] = {0,-EIO,-ETIMEDOUT};
    unsigned count = 0;
    for (int prior=0;prior<3;prior++)
    for (int stop=0;stop<3;stop++)
    for (int kfd=0;kfd<2;kfd++)
    for (int init=0;init<2;init++)
    for (int pending=0;pending<2;pending++)
    for (int clear=0;clear<3;clear++) {
        struct amdgpu_device a = {.terminal_parent_error=errors[prior], .kfd_debt=kfd, .mman={.initialized=init,.bdev={.pending=pending,.clear_error=errors[clear]}}};
        int pre = prior ? errors[prior] : stop ? errors[stop] : (kfd || (init && pending)) ? -EBUSY : 0;
        int expected = pre ? pre : init ? errors[clear] : 0;
        clear_calls = dummy_calls = 0;
        assert(amdgpu_terminal_parent_backing_fini(&a, errors[stop]) == expected);
        assert(a.terminal_parent_error == expected);
        assert(clear_calls == (!pre && init));
        assert(dummy_calls == !expected);
        ++count;
    }
    printf("%u parent disposition controls passed\n", count);
}
