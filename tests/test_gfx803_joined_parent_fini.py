"""Native patch geometry and exact joined KFD wrapper controls; no GPU."""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.gfx803_native_rfc_stage import exact_patch_postimages, digest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-native-parent-fini-status-joined-candidate.patch"


class JoinedParentFini(unittest.TestCase):
    def test_exact_geometry_and_real_git_apply(self):
        raw = PATCH.read_bytes()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            count = 0
            for sec in re.split(rb"^diff --git ", raw, flags=re.M)[1:]:
                rel = sec.split(b" ", 1)[0][2:].decode()
                lines, delta = [], 0
                for block in re.split(rb"^@@ ", sec, flags=re.M)[1:]:
                    m = re.match(rb"-(\d+),(\d+) \+(\d+),(\d+) @@\n", block)
                    self.assertIsNotNone(m)
                    o, oc, n, nc = map(int, m.groups())
                    self.assertEqual(n - o, delta)
                    old, new = [], []
                    for row in block[m.end():].splitlines(keepends=True):
                        if len(old) == oc and len(new) == nc:
                            break
                        self.assertIn(row[:1], (b" ", b"-", b"+"))
                        if row[:1] != b"+":
                            old.append(row[1:])
                        if row[:1] != b"-":
                            new.append(row[1:])
                    self.assertEqual((len(old), len(new)), (oc, nc))
                    self.assertGreaterEqual(o - 1, len(lines))
                    lines.extend(f"/* unique fixture {i} */\n".encode()
                                 for i in range(len(lines), o - 1))
                    lines.extend(old)
                    delta += nc - oc
                    count += 1
                p = root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"".join(lines) + b"/* tail */\n")
            exact_count, expected = exact_patch_postimages(root, raw)
            for flags in (["--check"], []):
                subprocess.run(["git", "apply", *flags, str(PATCH)],
                               cwd=root, check=True, timeout=90)
            self.assertEqual(count, exact_count)
            self.assertEqual(count, 10)
            self.assertEqual(len(expected), 5)
            for rel, sha in expected.items():
                self.assertEqual(digest(root / rel), sha)

    def test_compiled_exact_joined_wrappers(self):
        src = PATCH.read_text()
        bodies = []
        for name in ("kgd2kfd_suspend", "amdgpu_amdkfd_suspend"):
            post = "\n".join(l[1:] for l in src.splitlines()
                              if l[:1] in (" ", "+") and not l.startswith("+++ "))
            m = re.search(r"^int " + name + r"\([^;]*?\n\{[\s\S]*?^\}", post, re.M)
            self.assertIsNotNone(m, name)
            bodies.append(m[0])
        head = r'''#include <assert.h>
#include <stdbool.h>
#include <errno.h>
#include <stdio.h>
struct dqm;
struct ops { int (*stop)(struct dqm *); };
struct dqm { struct ops ops; int result, visits; };
struct kfd_node { struct dqm *dqm; int latch_count, reason; };
struct kfd_dev { bool init_complete; int num_nodes; struct kfd_node **nodes; int process_suspends, halt_result, halt_visits; };
struct amdgpu_device { struct { struct kfd_dev *dev; } kfd; bool in_s0ix; };
static int stop(struct dqm *d) { d->visits++; return d->result; }
static void kfd_gtt_sa_retirement_uncertain(struct kfd_node *n,int r) { n->latch_count++; n->reason=r; }
static void kgd2kfd_suspend_process(struct kfd_dev *k) { k->process_suspends++; }
static int kgd2kfd_stop_sched_all_nodes(struct kfd_dev *k) { k->halt_visits++; return k->halt_result; }
'''
        tail = r'''int main(void) {
    const int errors[]={0,-EIO,-ETIMEDOUT}; unsigned cases=0;
    struct dqm d[3]; struct kfd_node n[3];
    struct kfd_node *nodes[]={&n[0],&n[1],&n[2]};
    struct kfd_dev k={.num_nodes=3,.nodes=nodes};
    struct amdgpu_device a={.kfd={&k}};
    for(int init=0;init<2;init++) for(int proc=0;proc<2;proc++)
    for(int i=0;i<3;i++) for(int j=0;j<3;j++) for(int l=0;l<3;l++) {
        int e[]={errors[i],errors[j],errors[l]};
        for(int m=0;m<3;m++) { d[m]=(struct dqm){{stop},e[m],0}; n[m]=(struct kfd_node){&d[m],0,0}; }
        k.init_complete=init; k.process_suspends=0; k.halt_visits=0; a.in_s0ix=false;
        int expected=init?(e[0]?e[0]:e[1]?e[1]:e[2]):0;
        assert(amdgpu_amdkfd_suspend(&a,proc)==expected);
        for(int m=0;m<3;m++) {
            assert(d[m].visits==init);
            assert(n[m].latch_count==(init && e[m]!=0));
            assert(n[m].reason==(init?e[m]:0));
        }
        assert(k.process_suspends==(init&&proc)); assert(!k.halt_visits); cases++;
    }
    a.in_s0ix=true;
    for(int i=0;i<3;i++){k.halt_result=errors[i];k.halt_visits=0;assert(amdgpu_amdkfd_suspend(&a,true)==errors[i]);assert(k.halt_visits==1);cases++;}
    a.kfd.dev=NULL; assert(amdgpu_amdkfd_suspend(&a,true)==0);cases++;
    printf("%u/112 joined wrapper scenarios PASS\n",cases); assert(cases==112);
}
'''
        with tempfile.TemporaryDirectory() as d:
            c, exe = Path(d) / "fixture.c", Path(d) / "fixture"
            c.write_text(head + "\n".join(bodies) + "\n" + tail)
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-pedantic", str(c), "-o", str(exe)], check=True, timeout=30)
            out = subprocess.check_output([str(exe)], text=True, timeout=10)
            self.assertIn("112/112 joined wrapper scenarios PASS", out)


if __name__ == "__main__":
    unittest.main()
