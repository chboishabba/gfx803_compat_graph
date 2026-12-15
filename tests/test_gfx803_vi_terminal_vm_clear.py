"""CPU-only source controls for the terminal VI VM seal; no GPU acceptance."""
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-vi-kfd-terminal-vm-clear-candidate.patch"

class TerminalViVmClear(unittest.TestCase):
    def test_source_order(self):
        s = PATCH.read_text()
        manifest = json.loads((ROOT / "patches/gfx803-native-rfc-series.json").read_text())
        self.assertEqual(manifest["linux"]["drm_qualification_patches"][-1], PATCH.name)
        added = "\n".join(l[1:] for l in s.splitlines() if l.startswith("+") and not l.startswith("+++"))
        caller = added[added.index("if (vm->process_info != mem->process_info)"):]
        self.assertLess(caller.index("amdgpu_vm_retirement_tryseal_kfd"),
                        caller.index("vi_kfd_wait_published_cs"))
        self.assertLess(caller.index("vi_kfd_wait_published_cs"),
                        caller.index("amdgpu_vm_retirement_clear_kfd"))
        self.assertIn("flags & (AMDGPU_PTE_VALID | AMDGPU_PTE_PRT_FLAG(adev))", added)
        self.assertIn("WRITE_ONCE(vm->retirement_kfd_sealed, false)", added)
        self.assertNotIn("WRITE_ONCE(vm->retirement_publish_closed, false)", added)

    def test_exact_seal_helpers(self):
        added = "\n".join(l[1:] for l in PATCH.read_text().splitlines()
                          if l.startswith("+") and not l.startswith("+++"))
        match = re.search(r"static int amdgpu_vm_retirement_kfd_enter\([\s\S]*?"
                          r"int amdgpu_vm_retirement_tryseal_kfd\([\s\S]*?^\}", added, re.M)
        self.assertIsNotNone(match)
        head = r"""
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#define AMDGPU_FAMILY_VI 8
#define READ_ONCE(x) (x)
#define WRITE_ONCE(x,v) ((x)=(v))
#define lockdep_assert_held(x) assert(*(x))
struct amdgpu_device { int family; };
struct amdkfd_process_info { bool notifier_lock; };
struct amdgpu_vm { bool is_compute_context, retirement_kfd_userptr_blocked,
    retirement_publish_closed, retirement_kfd_sealed; int tlb_retirement_error,
    retirement_publish_sem; struct amdkfd_process_info *process_info; };
static bool down_write_trylock(int *s) { if(*s) return false; *s=-1; return true; }
static void up_write(int *s) { assert(*s==-1); *s=0; }
"""
        tail = r"""
int main(void) {
    struct amdgpu_device adev={8}; struct amdkfd_process_info pi={true};
    struct amdgpu_vm vm={.is_compute_context=true,.process_info=&pi};
    assert(amdgpu_vm_retirement_tryseal_kfd(&adev,&vm)==-EPERM && !vm.retirement_publish_sem);
    vm.retirement_kfd_userptr_blocked=true;
    assert(amdgpu_vm_retirement_kfd_enter(&adev,&vm,true)==-EPERM && !vm.retirement_publish_sem);
    vm.retirement_publish_sem=1;
    assert(amdgpu_vm_retirement_tryseal_kfd(&adev,&vm)==-EBUSY && vm.retirement_publish_sem==1);
    vm.retirement_publish_sem=0; vm.tlb_retirement_error=-EIO;
    assert(amdgpu_vm_retirement_tryseal_kfd(&adev,&vm)==-EIO && !vm.retirement_publish_sem);
    vm.tlb_retirement_error=0;
    assert(amdgpu_vm_retirement_tryseal_kfd(&adev,&vm)==0 && vm.retirement_publish_closed && vm.retirement_kfd_sealed && !vm.retirement_publish_sem);
    assert(amdgpu_vm_retirement_tryseal_kfd(&adev,&vm)==0 && !vm.retirement_publish_sem);
    assert(amdgpu_vm_retirement_kfd_enter(&adev,&vm,true)==0 && vm.retirement_publish_sem==-1);
    up_write(&vm.retirement_publish_sem);
    vm.retirement_kfd_sealed=false;
    assert(amdgpu_vm_retirement_kfd_enter(&adev,&vm,true)==-ESHUTDOWN && !vm.retirement_publish_sem);
    assert(amdgpu_vm_retirement_tryseal_kfd(&adev,&vm)==-ESHUTDOWN && !vm.retirement_publish_sem);
    adev.family=9; assert(amdgpu_vm_retirement_tryseal_kfd(&adev,&vm)==-EOPNOTSUPP);
    adev.family=8; vm.is_compute_context=false; assert(amdgpu_vm_retirement_tryseal_kfd(&adev,&vm)==-EOPNOTSUPP);
    vm.is_compute_context=true; vm.process_info=NULL; assert(amdgpu_vm_retirement_tryseal_kfd(&adev,&vm)==-EOPNOTSUPP);
    puts("12 isolated VI terminal seal cases PASS");
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp)/"seal.c", Path(tmp)/"seal"
            src.write_text(head + match.group(0) + "\n" + tail)
            subprocess.run(["cc", "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                            str(src), "-o", str(exe)], check=True, timeout=30)
            run = subprocess.run([str(exe)], capture_output=True, text=True,
                                 check=True, timeout=30)
            self.assertIn("12 isolated VI terminal seal cases PASS", run.stdout)

if __name__ == "__main__":
    unittest.main()
