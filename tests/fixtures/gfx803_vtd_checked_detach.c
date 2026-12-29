/* CPU-only positive-consumer leaf fixture. QI completion is a supplied stub. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <errno.h>
#include <stdio.h>
typedef uint16_t u16;
#define U16_MAX UINT16_MAX
#define PCI_COMMAND 4
#define PCI_COMMAND_MASTER 4
#define IOMMU_NO_PASID 0
struct context_entry { bool present; u16 did; };
struct q_inval { int unused; };
struct intel_iommu { int lock; struct context_entry *context; };
struct dmar_domain { int domain, lock; };
struct device_domain_info { struct dmar_domain *domain; bool domain_attached; int bus, devfn, link; };
struct device { int unused; };
static struct context_entry ctx, wrong;
static struct q_inval queue;
static struct intel_iommu im;
static struct dmar_domain dom;
static struct device_domain_info di;
static struct device dv;
static int mode, stage;
static int intel_terminal_dma_ready(struct intel_iommu *i, struct q_inval *q) { assert(i==&im&&q==&queue); return mode==1?-EIO:0; }
static int intel_terminal_dma_context_cleared(struct device_domain_info *d,struct intel_iommu *i,struct dmar_domain *p,struct context_entry *c,u16 did) { assert(d==&di&&i==&im&&p==&dom&&c==&ctx&&did==17); return mode==2?-ESTALE:0; }
#define to_pci_dev(d) (d)
static int pci_read_config_word(struct device *d,int r,u16 *v) { assert(d==&dv&&r==PCI_COMMAND); *v=mode==4?U16_MAX:mode==5?PCI_COMMAND_MASTER:0; return mode==3?-EIO:0; }
static void spin_lock(int *lock) { assert(!*lock); *lock=1; }
static void spin_unlock(int *lock) { assert(*lock==1); *lock=0; }
#define spin_lock_irqsave(l,f) do { (f)=0; spin_lock(l); } while(0)
#define spin_unlock_irqrestore(l,f) do { assert((f)==0); spin_unlock(l); } while(0)
static struct context_entry *iommu_context_addr(struct intel_iommu *i,int b,int d,int a) { assert(i==&im&&i->lock&&b==0&&d==0&&a==0); return mode==6?&wrong:mode==7?NULL:i->context; }
static bool context_present(struct context_entry *c) { return c->present; }
static u16 context_domain_id(struct context_entry *c) { return c->did; }
static void context_clear_entry(struct context_entry *c) { assert(stage==0&&im.lock&&di.domain_attached&&c==&ctx); c->did=0; ++stage; }
static void __iommu_flush_cache(struct intel_iommu *i,struct context_entry *c,size_t n) { assert(stage==1&&i==&im&&im.lock&&c==&ctx&&n==sizeof(ctx)); ++stage; }
static void iopf_for_domain_remove(int *p,struct device *d) { assert(stage==2&&!im.lock&&p==&dom.domain&&d==&dv); ++stage; }
static void cache_tag_unassign_domain(struct dmar_domain *p,struct device *d,int pasid) { assert(stage==3&&di.domain_attached&&p==&dom&&d==&dv&&pasid==0); ++stage; }
static void list_del(int *link) { assert(stage==4&&!di.domain_attached&&dom.lock&&link==&di.link); ++stage; }
static void domain_detach_iommu(struct dmar_domain *p,struct intel_iommu *i) { assert(stage==5&&!dom.lock&&!di.domain_attached&&di.domain==&dom&&p==&dom&&i==&im); ++stage; }
static int consume(void) {
    struct intel_iommu *iommu=&im; struct q_inval *qi=&queue;
    struct device_domain_info *info=&di; struct dmar_domain *domain=&dom;
    struct context_entry *context=&ctx; struct device *dev=&dv;
    u16 did=17, command; unsigned long flags; int ret;
#include "leaf.inc"
}
int main(void) {
    for(mode=0;mode<=9;mode++) {
        stage=0; ctx=(struct context_entry){mode==8,mode==9?18:17};
        im=(struct intel_iommu){0,&ctx}; dom=(struct dmar_domain){0};
        di=(struct device_domain_info){.domain=&dom,.domain_attached=true};
        int rc=consume();
        assert(!im.lock&&!dom.lock);
        if(mode==0) assert(!rc&&stage==6&&!di.domain_attached&&!di.domain&&ctx.did==0);
        else assert(rc<0&&!stage&&di.domain_attached&&di.domain==&dom&&ctx.did==(mode==9?18:17));
    }
    puts("1 positive native-consumer order; 9 refusal controls PASS");
}
