"""CPU-only native HMM escrow helper control. No GPU or DMA acceptance."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-hmm-physical-pin-owner-candidate.patch"

class EscrowTests(unittest.TestCase):
    def test_source_weld(self):
        s = PATCH.read_text()
        self.assertIn("INIT_LIST_HEAD(&batch->escrow_link)", s)
        self.assertLess(s.index("ret = amdgpu_hmm_pin_escrow_take(*prepared)"),
                        s.index("*owner = *prepared"))
        self.assertEqual(s.count("linked = amdgpu_hmm_pin_escrow_detach(batch)"), 2)
        self.assertEqual(s.count("if (linked)\n+\t\tmodule_put(THIS_MODULE);"), 2)

    def test_exact_helpers(self):
        added = "\n".join(l[1:] for l in PATCH.read_text().splitlines()
                          if l.startswith("+") and not l.startswith("+++"))
        helpers = re.search(r"static LIST_HEAD\(amdgpu_hmm_pin_escrow\);[\s\S]*?"
                            r"static bool amdgpu_hmm_pin_escrow_detach\([\s\S]*?^\}",
                            added, re.M)
        self.assertIsNotNone(helpers)
        head = r"""
#include <assert.h>
#include <stdbool.h>
#include <errno.h>
#include <stdio.h>
struct list_head { struct list_head *next, *prev; };
#define LIST_HEAD(name) struct list_head name = { &name, &name }
static void INIT_LIST_HEAD(struct list_head *h) { h->next=h->prev=h; }
static bool list_empty(struct list_head *h) { return h->next==h; }
static void list_add(struct list_head *n, struct list_head *h) { n->next=h->next; n->prev=h; h->next->prev=n; h->next=n; }
static void list_del_init(struct list_head *n) { n->next->prev=n->prev; n->prev->next=n->next; INIT_LIST_HEAD(n); }
#define DEFINE_SPINLOCK(name) int name
#define spin_lock(lock) do { assert(!*(lock)); *(lock)=1; } while(0)
#define spin_unlock(lock) do { assert(*(lock)); *(lock)=0; } while(0)
#define THIS_MODULE 0
static unsigned refs;
static bool module_available=true;
static bool try_module_get(int m) { (void)m; if(!module_available) return false; refs++; return true; }
static void module_put(int m) { (void)m; assert(refs); refs--; }
struct amdgpu_hmm_pin_batch { struct list_head escrow_link; };
"""
        tail = r"""
int main(void) {
 struct amdgpu_hmm_pin_batch a,b; INIT_LIST_HEAD(&a.escrow_link); INIT_LIST_HEAD(&b.escrow_link);
 assert(!amdgpu_hmm_pin_escrow_detach(&a) && refs==0);
 module_available=false; assert(amdgpu_hmm_pin_escrow_take(&a)==-ENODEV && list_empty(&a.escrow_link) && refs==0);
 module_available=true; assert(amdgpu_hmm_pin_escrow_take(&a)==0 && refs==1 && !list_empty(&amdgpu_hmm_pin_escrow));
 assert(amdgpu_hmm_pin_escrow_take(&a)==-EALREADY && refs==1);
 assert(amdgpu_hmm_pin_escrow_take(&b)==0 && refs==2);
 assert(amdgpu_hmm_pin_escrow_detach(&a)); module_put(THIS_MODULE);
 assert(refs==1 && !list_empty(&amdgpu_hmm_pin_escrow) && list_empty(&a.escrow_link));
 assert(!amdgpu_hmm_pin_escrow_detach(&a) && refs==1);
 assert(amdgpu_hmm_pin_escrow_detach(&b)); module_put(THIS_MODULE);
 assert(refs==0 && list_empty(&amdgpu_hmm_pin_escrow));
 assert(amdgpu_hmm_pin_escrow_take(&a)==0); assert(amdgpu_hmm_pin_escrow_detach(&a)); module_put(THIS_MODULE);
 assert(refs==0 && list_empty(&amdgpu_hmm_pin_escrow));
 puts("escrow helper: 8 lifecycle cases PASS");
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp)/"escrow.c", Path(tmp)/"escrow"
            src.write_text(head + helpers.group(0) + "\n" + tail)
            subprocess.run(["cc","-std=c11","-O1","-Wall","-Wextra","-Werror",
                            str(src),"-o",str(exe)], check=True, timeout=30)
            r = subprocess.run([str(exe)], check=True, timeout=30, text=True, capture_output=True)
            self.assertIn("8 lifecycle cases PASS", r.stdout)

if __name__ == "__main__":
    unittest.main()
