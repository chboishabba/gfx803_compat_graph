#include <stdbool.h>
#include <stdio.h>
#include <assert.h>
#include <stdatomic.h>
#include <errno.h>
#define PENDING_ERROR 1
#define DMA_FENCE_FLAG_ENABLE_SIGNAL_BIT 0
struct dma_fence { int error; unsigned long flags; bool signaled; };
struct dma_fence_array {struct dma_fence base; int num_pending; unsigned num_fences; struct dma_fence **fences;};
#define to_dma_fence_array(f) ((struct dma_fence_array *)(f))
#define atomic_read_acquire(p) (*(p))
#define test_bit(n,p) (!!(*(p)&(1UL<<(n))))
#define READ_ONCE(x) (x)
#define smp_rmb() atomic_thread_fence(memory_order_acquire)
static bool dma_fence_is_signaled(struct dma_fence *f) {return f->signaled;}
static void dma_fence_array_set_pending_error(struct dma_fence_array *array,int error) {if(error && array->base.error==PENDING_ERROR)array->base.error=error;}
static void dma_fence_array_clear_pending_error(struct dma_fence_array *array) {if(array->base.error==PENDING_ERROR)array->base.error=0;}
static bool original(struct dma_fence *fence)
{
 struct dma_fence_array *array=to_dma_fence_array(fence);
 int num_pending;
 unsigned int i;
 num_pending=atomic_read_acquire(&array->num_pending);
 if(test_bit(DMA_FENCE_FLAG_ENABLE_SIGNAL_BIT,&array->base.flags)) {
  if(num_pending<=0)goto signal;
  return false;
 }
 for(i=0;i<array->num_fences;++i) {
  if(dma_fence_is_signaled(array->fences[i]) && !--num_pending)goto signal;
 }
 return false;
 signal: dma_fence_array_clear_pending_error(array);return true;
}
static bool corrected(struct dma_fence *fence)
{
 struct dma_fence_array *array=to_dma_fence_array(fence);
 int num_pending;
 unsigned int i;
 num_pending=atomic_read_acquire(&array->num_pending);
 if(test_bit(DMA_FENCE_FLAG_ENABLE_SIGNAL_BIT,&array->base.flags)) {
  if(num_pending<=0)goto signal;
  return false;
 }
 for(i=0;i<array->num_fences;++i) {
  struct dma_fence *child=array->fences[i];
  if(!dma_fence_is_signaled(child))continue;
  smp_rmb();
  dma_fence_array_set_pending_error(array,READ_ONCE(child->error));
  if(! --num_pending)goto signal;
 }
 return false;
 signal: dma_fence_array_clear_pending_error(array);return true;
}
int main(void) {
 unsigned cases=0,old_false_success=0;
 for(unsigned n=1;n<=6;n++) {
  for(unsigned failures=0;failures<(1U<<n);failures++) {
   for(unsigned initial=0;initial<(1U<<n);initial++) {
    struct dma_fence child[6]={0},*ptr[6];
    struct dma_fence_array a={.base={.error=PENDING_ERROR},.num_pending=n,.num_fences=n,.fences=ptr},b=a;
    for(unsigned i=0;i<n;i++){ptr[i]=&child[i];child[i].error=failures&(1U<<i)?-EIO:0;child[i].signaled=!!(initial&(1U<<i));}
    bool all=initial==((1U<<n)-1);
    assert(original(&a.base)==all);assert(corrected(&b.base)==all);
    if(!all){for(unsigned i=0;i<n;i++)child[i].signaled=true;assert(original(&a.base));assert(corrected(&b.base));}
    assert(b.base.error==(failures?-EIO:0));
    if(failures&&a.base.error==0)old_false_success++;
    cases++;
   }
  }
 }
 printf("cases=%u original_false_success=%u corrected_false_success=0\n",cases,old_false_success);
}
