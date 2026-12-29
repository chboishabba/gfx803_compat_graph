#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>
struct ttm_resource;
struct ttm_buffer_object;
struct list_head { struct ttm_resource *first; struct list_head *owner; };
struct dma_resv { bool held; };
struct ttm_device_funcs { bool (*backing_retained)(struct ttm_buffer_object *); };
struct ttm_device { bool lru_lock; struct ttm_device_funcs *funcs; };
struct ttm_resource { struct ttm_buffer_object *bo; struct { struct list_head link; } lru; struct ttm_resource *next; };
struct ttm_buffer_object {
    struct { struct dma_resv *resv; } base;
    struct ttm_resource *resource;
    bool bulk_move, retirement_copy_pending, retained;
    int refs;
    struct ttm_device *bdev;
    void *ttm;
};
#define READ_ONCE(x) (x)
static int clears;
static struct ttm_buffer_object *active;
static void spin_lock(bool *p) { assert(!*p); *p=true; }
static void spin_unlock(bool *p) { assert(*p); *p=false; }
static struct ttm_resource *ttm_lru_first_res_or_null(struct list_head *p) { return p->first; }
static bool ttm_bo_get_unless_zero(struct ttm_buffer_object *bo) { if (!bo->refs) return false; bo->refs++; return true; }
static void ttm_bo_put(struct ttm_buffer_object *bo) { assert(!bo->bdev->lru_lock && bo->refs>1); bo->refs--; }
static bool dma_resv_trylock(struct dma_resv *p) { if(p->held) return false; p->held=true; return true; }
static void dma_resv_unlock(struct dma_resv *p) { assert(p->held); p->held=false; }
static bool retained(struct ttm_buffer_object *bo) { assert(bo->base.resv->held && bo->bdev->lru_lock); return bo->retained; }
static void list_del_init(struct list_head *p) { struct list_head *owner=p->owner; assert(owner && &owner->first->lru.link==p); active=owner->first->bo; assert(active->bdev->lru_lock); owner->first=owner->first->next; p->owner=NULL; }
static void ttm_tt_unpopulate(struct ttm_device *bdev, void *ttm) { assert(!bdev->lru_lock && active->base.resv->held && active->ttm==ttm); clears++; }
#include "leaf.inc"
int main(void) {
    struct ttm_device_funcs funcs={retained};
    struct ttm_device dev={false,&funcs};
    for(int i=0;i<8;i++) {
        struct dma_resv resv={i==1};
        struct ttm_buffer_object bo={.base={&resv},.bulk_move=i==2,.retirement_copy_pending=i==3,.retained=i==4,.refs=i==5?0:1,.bdev=&dev};
        struct ttm_resource res={.bo=&bo}; struct list_head list={.first=&res};
        res.lru.link.owner=&list; bo.resource=i==6?NULL:&res; bo.ttm=i==7?NULL:&bo;
        clears=0;
        int rc=ttm_device_clear_lru_dma_mappings(&dev,&list,true);
        assert(rc==(i==0||i==7?0:-EBUSY));
        assert(!dev.lru_lock && resv.held==(i==1) && bo.refs==(i==5?0:1));
        assert(clears==(i==0));
        assert(list.first==(i==0||i==7?NULL:&res));
    }
    struct dma_resv rs[2]={{false},{false}};
    struct ttm_buffer_object b[2]={{.base={&rs[0]},.refs=1,.bdev=&dev},{.base={&rs[1]},.refs=1,.bdev=&dev,.retained=true}};
    struct ttm_resource r[2]={{.bo=&b[0]},{.bo=&b[1]}};
    struct list_head list={.first=&r[0]};
    for(int i=0;i<2;i++){ b[i].resource=&r[i]; b[i].ttm=&b[i]; r[i].lru.link.owner=&list; }
    r[0].next=&r[1]; clears=0;
    assert(ttm_device_clear_lru_dma_mappings(&dev,&list,true)==-EBUSY);
    assert(clears==1 && list.first==&r[1] && !dev.lru_lock && !rs[0].held && !rs[1].held && b[0].refs==1 && b[1].refs==1);
    puts("9 checked clear controls passed");
}
