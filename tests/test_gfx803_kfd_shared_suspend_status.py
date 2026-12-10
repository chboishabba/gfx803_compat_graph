"""CPU-only extracted shared suspension status regression; not native qualification."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCHES = ROOT / 'patches/linux'
CANDIDATE = PATCHES / 'gfx803-kfd-shared-suspend-status-candidate.patch'
JOINED = PATCHES / 'gfx803-native-parent-fini-status-joined-candidate.patch'


def postimage(raw):
    return '\n'.join(line[1:] for line in raw.splitlines()
                     if line.startswith((' ', '+')) and not line.startswith('+++')) + '\n'


def extract(raw, signature):
    matches = re.findall(r'^' + re.escape(signature) + r'\n\{.*?^\}', raw, re.M | re.S)
    if len(matches) != 1:
        raise ValueError('missing or ambiguous function: ' + signature)
    return matches[0] + '\n'


PREFIX = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
struct task { int pid; };
struct kfd_process { struct task *lead_thread; int status; };
struct kfd_node;
struct dqm { struct { int (*stop)(struct dqm *); } ops; int status; };
struct kfd_node { struct dqm *dqm; };
struct kfd_dev { bool init_complete; int num_nodes; struct kfd_node *nodes[2]; };
static int kfd_locked, kfd_processes_mutex, kfd_processes_srcu, calls, fences, stops, uncertainty;
static struct task tasks[2];
static struct kfd_process procs[2];
#define KFD_QUEUE_EVICTION_TRIGGER_SUSPEND 0
#define WARN(...) ((void)0)
#define pr_err(...) ((void)0)
#define hash_for_each_rcu(table,temp,p,member) for ((temp)=0; (temp)<2 && ((p)=&procs[temp]); ++(temp))
static int srcu_read_lock(int *p) { (void)p; return 0; }
static void srcu_read_unlock(int *p,int i) { (void)p;(void)i; }
static int kfd_process_evict_queues(struct kfd_process *p,int x) {(void)x; ++calls; return p->status; }
static void signal_eviction_fence(struct kfd_process *p) { (void)p; ++fences; }
static void mutex_lock(int *p) { assert(!*p); *p=1; }
static void mutex_unlock(int *p) { assert(*p); *p=0; }
static int stop(struct dqm *d) {++stops; return d->status;}
static void kfd_gtt_sa_retirement_uncertain(struct kfd_node *n,int r) { (void)n; assert(r); ++uncertainty; }
'''

SUFFIX = r'''
static int first(int a,int b){return a?a:b;}
int main(void){
  int cases=0;
  for(int p0=0;p0<3;++p0) for(int p1=0;p1<3;++p1)
  for(int n0=0;n0<3;++n0) for(int n1=0;n1<3;++n1)
  for(int initialized=0;initialized<2;++initialized)
  for(int acquire=0;acquire<2;++acquire) for(int nested=0;nested<2;++nested) {
    struct dqm d[2]={{{stop},-n0},{{stop},-n1}};
    struct kfd_node nodes[2]={{&d[0]},{&d[1]}};
    struct kfd_dev k={initialized,2,{&nodes[0],&nodes[1]}};
    struct kfd_dev outer={true,0,{0,0}};
    procs[0]=(struct kfd_process){&tasks[0],-p0};
    procs[1]=(struct kfd_process){&tasks[1],-p1};
    kfd_locked=0; kfd_suspend_episode_status=-99;
    calls=fences=stops=uncertainty=0;
    if(nested) kgd2kfd_suspend_process(&outer);
    int global=first(-p0,-p1);
    // Nested acquisitions must preserve the original episode status even if the input changes.
    if(nested){procs[0].status=0;procs[1].status=0;}
    int ret=kgd2kfd_suspend(&k,acquire);
    assert(ret==(initialized?first(acquire?global:0,first(-n0,-n1)):0));
    assert(kfd_locked==nested+(initialized&&acquire));
    assert(calls==2*(nested||(initialized&&acquire)) && fences==calls);
    assert(stops==2*initialized && uncertainty==initialized*((n0!=0)+(n1!=0)));
    assert(kfd_processes_mutex==0);
    ++cases;
  }
  printf("%d status/accounting cases PASS\n",cases);
}
'''

class SharedSuspendStatus(unittest.TestCase):
    def test_extracted_status_transaction(self):
        candidate = CANDIDATE.read_text()
        body = postimage(candidate)
        joined = postimage(JOINED.read_text())
        stop = extract(joined, 'int kgd2kfd_suspend(struct kfd_dev *kfd, bool suspend_proc)')
        old = '\t\tkgd2kfd_suspend_process(kfd);'
        new = '\t\tfirst = kfd_suspend_process_status(kfd);'
        self.assertEqual(stop.count(old), 1)
        self.assertIn(new, body)
        stop = stop.replace(old, new)
        declarations = '\n'.join(line for line in body.splitlines() if line.startswith((
            'static int kfd_suspend_episode_status;', 'static int kfd_suspend_process_status(struct kfd_dev *kfd);')))
        self.assertEqual(len(declarations.splitlines()), 2)
        source = PREFIX + extract(body, 'int kfd_suspend_all_processes(void)') + declarations + '\n' + stop
        source += extract(body, 'static int kfd_suspend_process_status(struct kfd_dev *kfd)')
        source += extract(body, 'void kgd2kfd_suspend_process(struct kfd_dev *kfd)') + SUFFIX
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'fixture.c'
            exe = Path(tmp) / 'fixture'
            src.write_text(source)
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', str(src), '-o', str(exe)], check=True, timeout=30)
            r = subprocess.run([str(exe)], check=True, capture_output=True, text=True, timeout=30)
            self.assertEqual(r.stdout.strip(), '648 status/accounting cases PASS')


if __name__ == '__main__':
    unittest.main()
