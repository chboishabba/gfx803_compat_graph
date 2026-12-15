"""CPU-only alias extent arithmetic; no GPU, native locking or retirement test."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-vi-kfd-exact-retirement-scope-candidate.patch"

class AliasExtentTests(unittest.TestCase):
    def test_exact_range(self):
        added = "\n".join(l[1:] for l in PATCH.read_text().splitlines()
                          if l.startswith("+") and not l.startswith("+++"))
        m = re.search(r"static int vi_kfd_alias_range\([\s\S]*?^\}", added, re.M)
        self.assertIsNotNone(m)
        head = r"""
#include <stdint.h>
#include <stdbool.h>
#include <errno.h>
#include <assert.h>
#include <stdio.h>
typedef uint64_t u64;
#define U64_MAX UINT64_MAX
#define AMDGPU_GPU_PAGE_SHIFT 12
#define AMDGPU_GPU_PAGE_SIZE (1ULL << AMDGPU_GPU_PAGE_SHIFT)
"""
        tail = r"""
int main(void) {
 u64 s=0,l=0;
 #define C(base,size,aql,va,max,result) assert(vi_kfd_alias_range(base,size,aql,va,max,&s,&l)==result)
 C(4096,4096,false,4096,100,0); assert(s==1&&l==1);
 C(4096,8192,true,4096,100,0); assert(s==1&&l==2);
 C(4096,8192,true,12288,100,0); assert(s==3&&l==4);
 C(4096,8192,false,12288,100,-EINVAL);
 C(4096,8192,true,8192,100,-EINVAL);
 C(0,4096,false,0,100,-EINVAL);
 C(4096,0,false,4096,100,-EINVAL);
 C(4097,4096,false,4097,100,-EINVAL);
 C(4096,4097,false,4096,100,-EINVAL);
 C(4096,4096,false,4097,100,-EINVAL);
 C(U64_MAX-4095,8192,false,U64_MAX-4095,U64_MAX,-EOVERFLOW);
 C(U64_MAX-4095,4096,true,U64_MAX-4095,U64_MAX,-EOVERFLOW);
 C(U64_MAX-8191,8192,true,U64_MAX-8191,U64_MAX,-EOVERFLOW);
 C(U64_MAX-4095,4096,false,U64_MAX-4095,U64_MAX,0); assert(l==(U64_MAX>>12));
 C(4096,8192,false,4096,2,-ERANGE);
 C(4096,8192,true,12288,4,-ERANGE);
 puts("16 alias extent controls PASS");
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            src, exe = Path(tmp)/"scope.c", Path(tmp)/"scope"
            src.write_text(head + m.group(0) + "\n" + tail)
            subprocess.run(["cc","-std=c11","-O1","-Wall","-Wextra","-Werror",
                            str(src),"-o",str(exe)], check=True, timeout=30)
            r = subprocess.run([str(exe)],check=True,timeout=30,text=True,capture_output=True)
            self.assertIn("16 alias extent controls PASS",r.stdout)

if __name__ == "__main__":
    unittest.main()
