#include <stdbool.h>
#include <stddef.h>
#include <assert.h>
#include <errno.h>
#include <stdio.h>
struct sg_table { int payload; };
struct device { unsigned refs; };
enum dma_data_direction { DMA_BIDIRECTIONAL, DMA_TO_DEVICE };
struct batch { struct sg_table *dma_sg; struct device *dma_device; enum dma_data_direction dma_direction; };
struct ttm { struct sg_table *sg; };
struct gtt { struct batch *physical_pin; bool userptr_dma_mapped, physical_published; };
#define READ_ONCE(x) (x)
#define WRITE_ONCE(x,v) ((x)=(v))
static unsigned warnings, releases, moves, unbinds, populates;
#define WARN_ON_ONCE(x) ((x) ? (++warnings,true) : false)
static struct device *get_device(struct device *d){ ++d->refs; return d; }
static int check_identity(struct gtt *gtt, struct ttm *ttm, struct device *dev, enum dma_data_direction direction){
 if (gtt->userptr_dma_mapped != !!gtt->physical_pin->dma_sg ||
     (gtt->physical_pin->dma_sg &&
      (gtt->physical_pin->dma_sg != ttm->sg ||
       gtt->physical_pin->dma_device != dev ||
       gtt->physical_pin->dma_direction != direction)))
  return -EIO;
 return 0;
}
static void retain(struct gtt *gtt, struct ttm *ttm, struct device *dev, enum dma_data_direction direction){
 if (gtt->physical_pin) {
  gtt->physical_pin->dma_device = get_device(dev);
  gtt->physical_pin->dma_direction = direction;
  gtt->physical_pin->dma_sg = ttm->sg;
 }
 gtt->userptr_dma_mapped = true;
 if (gtt->physical_pin)
  WRITE_ONCE(gtt->physical_published, true);
}
static void release(struct batch *batch){
 if (!batch) return;
 if (WARN_ON_ONCE(batch->dma_sg || batch->dma_device)) return;
 ++releases;
}
static void unbind(struct gtt *gtt){
 if (READ_ONCE(gtt->physical_published)) return;
 ++unbinds;
}
static void unpopulate(struct gtt *gtt, struct ttm *ttm){
 if (READ_ONCE(gtt->physical_published)) {
  WARN_ON_ONCE(!gtt->physical_pin || gtt->physical_pin->dma_sg != ttm->sg);
  ttm->sg = NULL;
  return;
 }
 unbind(gtt);
 ttm->sg = NULL;
}
static int populate(struct gtt *gtt){
 if (READ_ONCE(gtt->physical_published)) return -EBUSY;
 ++populates; return 0;
}
static int move(struct gtt *gtt){
 if (READ_ONCE(gtt->physical_published)) return -EBUSY;
 ++moves; return 0;
}
int main(void){
 struct sg_table sg={42}, other={43}; struct device dev={1}, wrong={1};
 struct batch b={0}, unpublished={0}; struct ttm t={&sg}; struct gtt g={.physical_pin=&b};
 unsigned n=0;
 #define CHECK(x) do { assert(x); ++n; } while(0)
 CHECK(check_identity(&g,&t,&dev,DMA_BIDIRECTIONAL)==0);
 retain(&g,&t,&dev,DMA_BIDIRECTIONAL);
 CHECK(b.dma_sg==&sg && b.dma_device==&dev && dev.refs==2 && g.physical_published && g.userptr_dma_mapped);
 CHECK(check_identity(&g,&t,&dev,DMA_BIDIRECTIONAL)==0);
 CHECK(check_identity(&g,&t,&wrong,DMA_BIDIRECTIONAL)==-EIO);
 CHECK(check_identity(&g,&t,&dev,DMA_TO_DEVICE)==-EIO);
 t.sg=&other; CHECK(check_identity(&g,&t,&dev,DMA_BIDIRECTIONAL)==-EIO); t.sg=&sg;
 g.userptr_dma_mapped=false; CHECK(check_identity(&g,&t,&dev,DMA_BIDIRECTIONAL)==-EIO); g.userptr_dma_mapped=true;
 release(&b); CHECK(releases==0 && warnings==1);
 CHECK(move(&g)==-EBUSY && moves==0);
 unbind(&g); CHECK(unbinds==0);
 unpopulate(&g,&t); CHECK(t.sg==NULL && b.dma_sg==&sg && sg.payload==42 && dev.refs==2);
 CHECK(populate(&g)==-EBUSY && populates==0);
 CHECK(check_identity(&g,&t,&dev,DMA_BIDIRECTIONAL)==-EIO);
 release(&unpublished); CHECK(releases==1);
 struct gtt ordinary={0}; struct ttm normal={&other};
 CHECK(move(&ordinary)==0 && moves==1);
 CHECK(populate(&ordinary)==0 && populates==1);
 unpopulate(&ordinary,&normal); CHECK(unbinds==1 && normal.sg==NULL);
 printf("%u/%u source-equivalent SG ownership control checks passed\n",n,n);
 return 0;
}
