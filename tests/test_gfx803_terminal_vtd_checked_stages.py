"""CPU-only VT-d candidate checks. No MMIO, device, DMA or release acceptance."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-terminal-vtd-dma-isolation-candidate.patch"

class VtdTerminalChecks(unittest.TestCase):
    def test_source_order(self):
        s = PATCH.read_text()
        self.assertEqual(s.count("qi_submit_sync(iommu, &desc, 1, 0)"), 2)
        self.assertNotIn("return qi_submit_sync(iommu, desc, ARRAY_SIZE(desc), 0)", s)
        block = s[s.index("+int pci_dev_terminal_dma_block(struct pci_dev *pdev)\n+{"):]
        self.assertLess(block.index("ops->terminal_dma_drain(dev, true)"),block.index("pci_clear_master(pdev)"))
        self.assertLess(block.index("pci_clear_master(pdev)"),block.index("ops->terminal_dma_drain(dev, false)"))
        self.assertIn("PCI_COMMAND_MASTER",block.split("ops->terminal_dma_drain(dev, false)",1)[1])
        for guard in ("ops->release_domain != ops->blocked_domain",
                      "dev->iommu->require_direct",
                      "dev->iommu->attach_deferred",
                      "group->domain != group->default_domain",
                      "group->recovery_cnt != (gdev->terminal_blocked ? 1U : 0U)",
                      "gdev->blocked != gdev->terminal_blocked"):
            self.assertLess(block.index(guard), block.index("ops->terminal_dma_drain(dev, true)"))

    def test_exact_native_helpers(self):
        added = "\n".join(l[1:] for l in PATCH.read_text().splitlines()
                          if l.startswith("+") and not l.startswith("+++"))
        m = re.search(r"static int intel_terminal_dma_ready\([\s\S]*?"
                      r"static int intel_terminal_dma_drain\([\s\S]*?^\}", added, re.M)
        self.assertIsNotNone(m)
        head = r"""
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
typedef uint32_t u32;
#define U32_MAX UINT32_MAX
#define DMA_GSTS_TES 1u
#define DMA_GSTS_QIES 2u
#define DMAR_GSTS_REG 0
#define DMA_CCMD_GLOBAL_INVL 1u
#define QI_CC_GRAN(v) ((v)<<4)
#define QI_CC_TYPE 1u
#define DMA_TLB_GLOBAL_FLUSH 2u
struct q_inval { int x; };
struct context_entry { bool present; };
struct intel_iommu { struct q_inval *qi; unsigned cap; bool scalable; int lock; u32 *reg; struct context_entry *ctx; };
struct device_domain_info { struct intel_iommu *iommu; unsigned bus,devfn; bool ats_enabled,pasid_enabled,pri_enabled,domain_attached; void *domain; };
struct device { bool pci,sub; struct device_domain_info *info; };
struct qi_desc { unsigned long qw0,qw1,qw2,qw3; };
static bool dev_is_pci(struct device *dev) { return dev->pci; }
static bool dev_is_real_dma_subdevice(struct device *dev) { return dev->sub; }
static struct device_domain_info *dev_iommu_priv_get(struct device *dev) { return dev->info; }
static bool sm_supported(struct intel_iommu *i) { return i->scalable; }
static bool cap_read_drain(unsigned cap) { return cap&1; }
static bool cap_write_drain(unsigned cap) { return cap&2; }
static u32 readl(u32 *reg) { return *reg; }
#define spin_lock(p) do { assert(!*(p)); *(p)=1; } while(0)
#define spin_unlock(p) do { assert(*(p)); *(p)=0; } while(0)
static struct context_entry *iommu_context_addr(struct intel_iommu *i,unsigned b,unsigned d,int alloc) { (void)b;(void)d;(void)alloc;return i->ctx; }
static bool context_present(struct context_entry *c) { return c->present; }
static int calls,fail_at,change_at,change_kind;
static struct q_inval replacement;
static void qi_desc_iotlb(struct intel_iommu *i,int did,int addr,int order,int type,struct qi_desc *d) { (void)i;(void)did;(void)addr;(void)order;d->qw0=type; }
static int qi_submit_sync(struct intel_iommu *i,struct qi_desc *d,unsigned n,unsigned options) { (void)d;(void)options;assert(n==1);++calls;if(calls==change_at) { if(change_kind==1)i->qi=&replacement; if(change_kind==2)*i->reg=0; if(change_kind==3)i->ctx->present=true; }return calls==fail_at?-EIO:0; }
"""
        tail = r"""
int main(void) {
 struct q_inval q={0}; struct context_entry c={false}; u32 gsts=3;
 struct intel_iommu i={.qi=&q,.cap=3,.reg=&gsts,.ctx=&c}; struct device_domain_info info={.iommu=&i}; struct device dev={.pci=true,.info=&info};
 #define CHECK(expected,n) do { calls=0; assert(intel_terminal_dma_drain(&dev,false)==(expected)); assert(calls==(n)); assert(!i.lock); } while(0)
 CHECK(0,2); calls=0; assert(intel_terminal_dma_drain(&dev,true)==0&&calls==0);
 dev.info=NULL; CHECK(-ENODEV,0); dev.info=&info;
 i.qi=NULL; CHECK(-EOPNOTSUPP,0); i.qi=&q;
 i.cap=1; CHECK(-EOPNOTSUPP,0); i.cap=3;
 info.ats_enabled=true; CHECK(-EOPNOTSUPP,0); info.ats_enabled=false;
 info.domain_attached=true; CHECK(-EBUSY,0); info.domain_attached=false;
 info.domain=&info; CHECK(-EBUSY,0); info.domain=NULL;
 c.present=true; CHECK(-EIO,0); c.present=false;
 gsts=U32_MAX; CHECK(-EIO,0); gsts=3;
 fail_at=1; CHECK(-EIO,1); fail_at=2; CHECK(-EIO,2); fail_at=0;
 change_at=1; change_kind=1; CHECK(-EIO,1); i.qi=&q;
 change_at=2; change_kind=2; CHECK(-EIO,2); gsts=3;
 change_at=1; change_kind=3; CHECK(-EIO,1); c.present=false;
 change_at=2; CHECK(-EIO,2); c.present=false;
 change_at=0; CHECK(0,2);
 puts("VT-d helper: 17 decision scenarios PASS");
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp)/"vtd.c", Path(tmp)/"vtd"
            src.write_text(head + m.group(0) + "\n" + tail)
            subprocess.run(["cc","-std=gnu11","-O1","-Wall","-Wextra","-Werror",
                            str(src),"-o",str(exe)], check=True, timeout=30)
            r = subprocess.run([str(exe)], check=True, timeout=30, text=True, capture_output=True)
            self.assertIn("17 decision scenarios PASS",r.stdout)

if __name__ == "__main__":
    unittest.main()
