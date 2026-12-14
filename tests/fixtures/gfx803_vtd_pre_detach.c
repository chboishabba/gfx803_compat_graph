/* CPU-only stubs. Never execute real IOMMU, PCI or DMA operations. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>
typedef uint16_t u16;
typedef uint32_t u32;
#define U16_MAX UINT16_MAX
#define U32_MAX UINT32_MAX
#define IOMMU_DOMAIN_DMA 1
#define PCI_COMMAND 4
#define PCI_COMMAND_MASTER 4
#define PCI_DEVID(b,d) (((b)<<8)|(d))
#define DMAR_GSTS_REG 0
#define DMA_GSTS_TES 1
#define DMA_GSTS_QIES 2
#define QI_CC_GRAN(x) (x)
#define DMA_CCMD_GLOBAL_INVL 2
#define QI_CC_TYPE 1
#define DMA_TLB_GLOBAL_FLUSH 4
#define EXPORT_SYMBOL_GPL(x)
#define guard(x) stub_guard
struct iommu_domain { int type; };
struct iommu_domain_info { u16 did; };
struct q_inval { int unused; };
struct qi_desc { unsigned long qw0; };
struct context_entry { bool present; u16 did; };
struct dmar_domain { struct iommu_domain domain; struct iommu_domain_info *iommu_array; };
struct intel_iommu { struct q_inval *qi; u32 *reg; int seq_id, cap, lock; bool scalable; struct context_entry *context; };
struct device_domain_info { struct intel_iommu *iommu; struct dmar_domain *domain; bool domain_attached, ats_enabled, pasid_enabled, pri_enabled; int bus,devfn; };
struct group_device { bool blocked,terminal_blocked; unsigned reset_depth; };
struct iommu_group { int mutex,devices,pasid_array,owner; struct iommu_domain *domain,*default_domain,*blocking_domain; unsigned recovery_cnt; };
struct dev_iommu { bool require_direct,attach_deferred; };
struct device { struct iommu_group *iommu_group; struct dev_iommu *iommu; struct device_domain_info *priv; bool is_pci,subdevice; };
struct pci_bus { int number; };
struct pci_dev { struct device dev; struct pci_bus *bus; int devfn; bool master,pcie,alias; };
struct iommu_ops { int (*terminal_dma_drain)(struct device *,bool); struct iommu_domain *blocked_domain,*release_domain; };
static struct pci_dev pdev;
static struct pci_bus bus;
static struct iommu_group group;
static struct group_device gdev;
static struct dev_iommu dev_iommu;
static struct device_domain_info info;
static struct intel_iommu iommu;
static struct q_inval qi,other_qi;
static struct dmar_domain domain;
static struct iommu_domain blocked;
static struct iommu_domain_info owner;
static struct context_entry ctx,other_ctx;
static struct iommu_ops ops;
static u32 status;
static int steps,fail_at,qi_calls,qi_paid,detach_count,detach_step,flushes,mutation,mutate_stage;
static bool hit(void) { return ++steps==fail_at; }
static void stub_guard(int *m) { assert(m==&group.mutex); }
static bool dev_is_pci(struct device *d) { return d->is_pci; }
static bool dev_is_real_dma_subdevice(struct device *d) { return d->subdevice; }
static bool dev_has_iommu(struct device *d) { return d->iommu!=NULL; }
static bool pci_is_pcie(struct pci_dev *p) { return p->pcie; }
static struct device_domain_info *dev_iommu_priv_get(struct device *d) { return d->priv; }
static const struct iommu_ops *dev_iommu_ops(struct device *d) { return &ops; }
static struct group_device *__dev_to_gdev(struct device *d) { return &gdev; }
static int list_count_nodes(int *n) { return *n; }
static bool xa_empty(int *n) { return !*n; }
static struct iommu_domain_info *xa_load(struct iommu_domain_info **a,int seq) { return hit()?NULL:*a; }
static bool sm_supported(struct intel_iommu *i) { return i->scalable; }
static bool cap_read_drain(int c) { return c&1; }
static bool cap_write_drain(int c) { return c&2; }
static u32 readl(u32 *p) { return hit()?U32_MAX:*p; }
static void spin_lock(int *l) { assert(!*l); ++*l; }
static void spin_unlock(int *l) { assert(*l==1); --*l; }
static struct context_entry *iommu_context_addr(struct intel_iommu *i,int b,int d,int alloc) { assert(i->lock==1); return hit()?NULL:i->context; }
static bool context_present(struct context_entry *c) { return c->present; }
static u16 context_domain_id(struct context_entry *c) { return c->did; }
static void context_clear_present(struct context_entry *c) { assert(c==&ctx&&info.domain_attached&&domain.iommu_array==&owner); c->present=false; }
static void __iommu_flush_cache(struct intel_iommu *i,struct context_entry *c,size_t n) { assert(i->lock==1&&!c->present&&n==sizeof(*c)); ++flushes; }
static void qi_desc_iotlb(struct intel_iommu *i,int did,int addr,int sz,int type,struct qi_desc *d) { d->qw0=type; }
static int qi_submit_sync(struct intel_iommu *i,struct qi_desc *d,int count,int options) {
    assert(i==&iommu&&count==1&&options==0);
    assert(info.domain_attached&&info.domain==&domain&&domain.iommu_array==&owner);
    assert(!ctx.present&&ctx.did==owner.did&&!detach_count&&flushes==1);
    if(!qi_calls) assert(!pdev.master);
    ++qi_calls; assert(qi_calls<=2);
    if(hit()) return -EIO;
    ++qi_paid;
    if(qi_calls==mutate_stage) switch(mutation) {
      case 1: ctx.present=true; break;
      case 2: ++owner.did; break;
      case 3: iommu.context=&other_ctx; break;
      case 4: iommu.qi=&other_qi; break;
      case 5: status=DMA_GSTS_TES; break;
      case 6: domain.iommu_array=NULL; break;
      case 7: pdev.master=true; break;
    }
    return 0;
}
static int pci_for_each_dma_alias(struct pci_dev *p,int (*cb)(struct pci_dev *,u16,void *),void *data) { return cb(p,PCI_DEVID(p->bus->number,p->devfn)+(p->alias?1:0),data); }
static void pci_clear_master(struct pci_dev *p) { p->master=false; }
static int pci_read_config_word(struct pci_dev *p,int r,u16 *v) { if(hit())return -EIO; *v=p->master?PCI_COMMAND_MASTER:0; return 0; }
static int __iommu_group_alloc_blocking_domain(struct iommu_group *g) { if(hit())return -ENOMEM; g->blocking_domain=&blocked; return 0; }
static int __iommu_attach_device(struct iommu_domain *b,struct device *d,struct iommu_domain *old) {
    assert(b==&blocked&&old==&domain.domain&&d==&pdev.dev);
    assert(qi_paid==2&&info.domain_attached&&info.domain==&domain&&domain.iommu_array==&owner&&!ctx.present&&ctx.did==owner.did&&!pdev.master);
    if(hit())return -EIO;
    detach_step=steps; ++detach_count;
    info.domain_attached=false; info.domain=NULL; domain.iommu_array=NULL;
    return 0;
}
#include "intel.c"
#include "generic.c"
static void init(void) {
    memset(&group,0,sizeof(group)); memset(&gdev,0,sizeof(gdev)); memset(&dev_iommu,0,sizeof(dev_iommu));
    owner.did=17; ctx=(struct context_entry){true,17}; other_ctx=(struct context_entry){false,17};
    domain=(struct dmar_domain){{IOMMU_DOMAIN_DMA},&owner};
    status=DMA_GSTS_TES|DMA_GSTS_QIES;
    iommu=(struct intel_iommu){.qi=&qi,.reg=&status,.cap=3,.context=&ctx};
    info=(struct device_domain_info){.iommu=&iommu,.domain=&domain,.domain_attached=true};
    group.devices=1; group.domain=group.default_domain=&domain.domain;
    ops=(struct iommu_ops){intel_terminal_dma_drain,&blocked,&blocked};
    pdev=(struct pci_dev){.dev={&group,&dev_iommu,&info,true,false},.bus=&bus,.master=true,.pcie=true};
    steps=fail_at=qi_calls=qi_paid=detach_count=detach_step=flushes=mutation=mutate_stage=0;
}
int main(void) {
    init(); assert(!pci_dev_terminal_dma_block(&pdev));
    assert(detach_count==1&&qi_paid==2&&gdev.terminal_blocked&&group.recovery_cnt==1);
    const int total=steps,detached=detach_step;
    assert(total>detached);
    assert(pci_dev_terminal_dma_block(&pdev)==-EOPNOTSUPP&&detach_count==1);
    for(int i=1;i<=total;i++) {
        init(); fail_at=i; assert(pci_dev_terminal_dma_block(&pdev)<0);
        assert(steps>=i);
        if(i<=detached) { assert(!detach_count&&info.domain_attached&&domain.iommu_array==&owner&&!gdev.terminal_blocked); }
        else { assert(detach_count==1&&qi_paid==2&&gdev.terminal_blocked); }
        assert(!iommu.lock);
    }
    for(int m=1;m<=7;m++) for(int stage=1;stage<=2;stage++) {
        init(); mutation=m; mutate_stage=stage;
        assert(pci_dev_terminal_dma_block(&pdev)<0);
        assert(!detach_count&&info.domain_attached&&!gdev.terminal_blocked&&!iommu.lock);
    }
    init(); pdev.alias=true; assert(pci_dev_terminal_dma_block(&pdev)<0&&!qi_calls&&ctx.present);
    init(); info.ats_enabled=true; assert(pci_dev_terminal_dma_block(&pdev)<0&&!qi_calls&&ctx.present);
    init(); iommu.scalable=true; assert(pci_dev_terminal_dma_block(&pdev)<0&&!qi_calls&&ctx.present);
    init(); iommu.cap=1; assert(pci_dev_terminal_dma_block(&pdev)<0&&!qi_calls&&ctx.present);
    init(); ctx.present=false; assert(pci_dev_terminal_dma_block(&pdev)<0&&!qi_calls&&info.domain_attached);
    init(); ctx.did=19; assert(pci_dev_terminal_dma_block(&pdev)<0&&!qi_calls&&info.domain_attached);
    printf("%d fallible call boundaries; 14 intermediate changes; 6 scope refusals; 2 success/repeat controls\n",total);
    return 0;
}
