/* CPU-only lifecycle fault injection. No Linux ABI or GPU operations. */
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
enum { N=3 };
struct allocation { unsigned generation; bool owned, exposed, retired; };
struct recovery { struct allocation a[N]; bool writer, failed, scheduler; unsigned gen; };
static bool release(struct allocation *a)
{
    if (!a->owned || (a->exposed && !a->retired)) return false;
    a->owned=false;
    return true;
}
static void start(struct recovery *r, unsigned n, bool exposed, bool success)
{
    assert(n<N && !r->a[n].owned && !r->failed);
    r->a[n]=(struct allocation){r->gen,true,exposed,false};
    if (!success) r->failed=true;
}
static bool retire(struct allocation *a, unsigned generation, bool dma_stopped)
{
    if (!a->owned || a->generation!=generation || !dma_stopped) return false;
    a->retired=true; return true;
}
static bool resume(struct recovery *r, bool mapped, bool vm_ready)
{
    if (r->writer || r->failed || !mapped || !vm_ready) return false;
    for(unsigned n=0;n<N;n++)
        if (!r->a[n].owned || r->a[n].generation!=r->gen || r->a[n].retired) return false;
    r->scheduler=true; return true;
}
int main(void)
{
    unsigned checks=0;
    for(unsigned failed=0;failed<N;failed++)
      for(unsigned mask=0;mask<(1u<<N);mask++){
        struct recovery r={.writer=true,.gen=1};
        for(unsigned n=0;n<=failed;n++) start(&r,n,(mask>>n)&1,n!=failed);
        assert(!resume(&r,true,true));
        r.writer=false; assert(!resume(&r,true,true));
        for(unsigned n=0;n<=failed;n++){
          if(r.a[n].exposed){
            assert(!release(&r.a[n]));
            assert(!retire(&r.a[n],2,true));
            assert(!retire(&r.a[n],1,false));
            assert(retire(&r.a[n],1,true));
          }
          assert(release(&r.a[n]));
        }
        checks++;
      }
    struct recovery r={.writer=true,.gen=2};
    for(unsigned n=0;n<N;n++) start(&r,n,true,true);
    assert(!resume(&r,true,true));
    r.writer=false;
    assert(!resume(&r,false,true)); assert(!resume(&r,true,false));
    assert(resume(&r,true,true)); checks++;
    printf("lifecycle fixtures %u PASS (abstract CPU only)\n",checks);
}
