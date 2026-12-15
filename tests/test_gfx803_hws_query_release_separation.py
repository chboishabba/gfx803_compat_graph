"""CPU-only equivalence of the original HWS candidate and structural split."""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-hws-query-release-separation-candidate.patch"

HARNESS = r'''
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include <errno.h>
#include <string.h>
typedef uint64_t u64;
#define U64_MAX UINT64_MAX
#define IP_VERSION(a,b,c) (a)
#define KFD_GC_VERSION(n) ((n)->version)
#define READ_ONCE(x) (x)
#define WRITE_ONCE(x,v) ((x)=(v))
#define KFD_FENCE_COMPLETED 99
#define KFD_FENCE_INIT 77
#define USE_DEFAULT_GRACE_PERIOD 0
#define KFD_DEQUEUE_WAIT_SET_SCH_WAVE 1
#define KFD_DEQUEUE_WAIT_RESET 2
#define KFD_MQD_TYPE_HIQ 0
#define queue_preemption_timeout_ms 5
#define mb() ((void)0)
#define dma_rmb() ((void)0)
#define dev_err(d,...) ((void)(d))
enum kfd_unmap_queues_filter {KFD_UNMAP_QUEUES_FILTER_DYNAMIC_QUEUES,KFD_UNMAP_QUEUES_FILTER_ALL_QUEUES,OTHER};
struct device {int dummy;}; struct domain {int sem;}; struct adev {struct device *dev;struct domain *reset_domain;}; struct kfd {bool gtt_retirement_uncertain;}; struct node {struct adev *adev;struct kfd *kfd;int version;}; struct queue {void *mqd;};struct priv {struct queue *queue;};struct packet {struct priv *priv_queue;};struct mqd_manager {bool(*check_preemption_failed)(struct mqd_manager*,void*);};
struct device_queue_manager {struct node *dev;struct packet packet_mgr;struct mqd_manager *mqd_mgrs[1];bool sched_running,active_runlist,is_hws_hang;u64 hws_query_seq,hws_retired_seq,hws_all_retired_seq,*fence_addr,fence_gpu_addr;};
struct config {int stage;bool preempt,sdma,reset_fail,fed,in_reset,lock_fail;}; static struct config cfg;
static int trace[64],len;static int *held; static void event(int n){assert(len<64);trace[len++]=n;}
static bool down_read_trylock(int *s){event(1);if(cfg.lock_fail)return false;assert(!*s);*s=1;return true;}
static void up_read(int *s){assert(*s==1);event(2);*s=0;}
static void kfd_gtt_sa_retirement_uncertain(struct node*n,int r){assert(r);event(3);n->kfd->gtt_retirement_uncertain=true;}
static int pm_config_dequeue_wait_counts(struct packet*p,int a,uint32_t g){(void)p;(void)g;assert(*held);event(4+a);return cfg.stage==(a==1?1:5)?-EIO:0;}
static int pm_send_unmap_queue(struct packet*p,enum kfd_unmap_queues_filter f,uint32_t a,bool b){(void)p;(void)f;(void)a;(void)b;assert(*held);event(7);return cfg.stage==2?-EIO:0;}
static int pm_send_query_status(struct packet*p,u64 a,u64 b){(void)p;(void)a;(void)b;assert(*held);event(8);return cfg.stage==3?-EIO:0;}
static int amdkfd_fence_wait_timeout(struct device_queue_manager*d,u64 q,int t){(void)d;(void)q;(void)t;assert(*held);event(9);return cfg.stage==4?-ETIME:0;}
static void kfd_hws_hang(struct device_queue_manager*d){event(10);kfd_gtt_sa_retirement_uncertain(d->dev,-ETIME);}
static bool check(struct mqd_manager*m,void*p){(void)m;(void)p;event(11);return cfg.preempt;}
static bool reset_queues_on_hws_hang(struct device_queue_manager*d,bool s){(void)d;event(12+s);return cfg.reset_fail;}
static bool sdma_has_hang(struct device_queue_manager*d){(void)d;event(14);return cfg.sdma;}
static bool amdgpu_amdkfd_is_fed(struct adev*a){(void)a;return cfg.fed;}
static bool amdgpu_in_reset(struct adev*a){(void)a;return cfg.in_reset;}
static void pm_release_ib(struct packet*p){(void)p;assert(*held);event(15);}
#define unmap_queues_cpsch old_unmap
#include "old.c"
#undef unmap_queues_cpsch
#include "prepare.c"
#include "wrapper.c"
struct result{int rc,trace[64],n;bool active,hang,uncertain;u64 query,retired,all,fence;};
static struct result run(bool newer,int version,unsigned flags,enum kfd_unmap_queues_filter f,bool reset,uint32_t grace){
 struct domain dm={0};struct device dv={0};struct adev a={&dv,&dm};struct kfd k={!!(flags&1)};struct node n={&a,&k,version};struct queue q={0};struct priv p={&q};struct mqd_manager m={check};u64 fence=123;struct device_queue_manager d={.dev=&n,.packet_mgr={&p},.mqd_mgrs={&m},.sched_running=!!(flags&2),.active_runlist=!!(flags&4),.hws_query_seq=(flags&8)?U64_MAX:1,.fence_addr=&fence};
 held=&dm.sem;len=0;memset(trace,0,sizeof(trace));int r=(newer?unmap_queues_cpsch:old_unmap)(&d,f,0,grace,reset);assert(dm.sem==0);
 struct result out={0};out.rc=r;out.n=len;memcpy(out.trace,trace,sizeof(trace));out.active=d.active_runlist;out.hang=d.is_hws_hang;out.uncertain=k.gtt_retirement_uncertain;out.query=d.hws_query_seq;out.retired=d.hws_retired_seq;out.all=d.hws_all_retired_seq;out.fence=fence;return out;
}
int main(void){unsigned count=0;for(int v=8;v<=9;v++)for(unsigned a=0;a<16;a++)for(unsigned b=0;b<64;b++)for(int stage=0;stage<6;stage++)for(int f=0;f<3;f++)for(int reset=0;reset<2;reset++)for(int g=0;g<2;g++){
 cfg=(struct config){stage,!!(b&1),!!(b&2),!!(b&4),!!(b&8),!!(b&16),!!(b&32)};struct result x=run(false,v,a,f,reset,g),y=run(true,v,a,f,reset,g);assert(x.rc==y.rc&&x.n==y.n&&!memcmp(x.trace,y.trace,sizeof(x.trace))&&x.active==y.active&&x.hang==y.hang&&x.uncertain==y.uncertain&&x.query==y.query&&x.retired==y.retired&&x.all==y.all&&x.fence==y.fence);count++;
 }printf("%u/%u exact-body stub equivalence cases PASS\n",count,count);}
'''


class HwsQueryReleaseSeparation(unittest.TestCase):
    def test_exact_patch_and_compiled_equivalence(self):
        text = PATCH.read_text()
        hunk = re.search(r"^@@ -(\d+),(\d+) \+(\d+),(\d+) @@\n", text, re.M)
        self.assertIsNotNone(hunk)
        rows = text[hunk.end():].splitlines()
        self.assertTrue(all(row[:1] in (" ", "-", "+") for row in rows))
        old = "\n".join(row[1:] for row in rows if row[0] != "+") + "\n"
        new = "\n".join(row[1:] for row in rows if row[0] != "-") + "\n"
        self.assertEqual(len(old.splitlines()), int(hunk[2]))
        self.assertEqual(len(new.splitlines()), int(hunk[4]))
        self.assertEqual(hunk[1], hunk[3])
        rel = re.search(r"^--- a/(.+)$", text, re.M)[1]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            native = root / rel
            native.parent.mkdir(parents=True)
            prefix = "/* fixture */\n" * (int(hunk[1]) - 1)
            native.write_text(prefix + old + "/* tail */\n")
            for flags in (["--check"], []):
                subprocess.run(["git", "apply", *flags, str(PATCH)],
                               cwd=root, check=True, timeout=30)
            self.assertEqual(native.read_text(), prefix + new + "/* tail */\n")
            for source, name, dest in (
                (old, "unmap_queues_cpsch", "old.c"),
                (new, "unmap_queues_cpsch_prepare_locked", "prepare.c"),
                (new, "unmap_queues_cpsch", "wrapper.c"),
            ):
                match = re.search(r"^static int " + name +
                                  r"\([^;]*?\n\{[\s\S]*?^\}", source, re.M)
                self.assertIsNotNone(match, name)
                (root / dest).write_text(match[0])
            prepare = (root / "prepare.c").read_text()
            self.assertNotIn("pm_release_ib", prepare)
            self.assertNotIn("up_read(", prepare)
            (root / "harness.c").write_text(HARNESS)
            subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra",
                            "-Werror", "harness.c", "-o", "harness"],
                           cwd=root, check=True, timeout=30)
            result = subprocess.check_output([str(root / "harness")],
                                             cwd=root, text=True, timeout=10)
            self.assertIn("147456/147456 exact-body stub equivalence cases PASS", result)


if __name__ == "__main__":
    unittest.main()
