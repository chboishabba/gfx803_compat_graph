#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <errno.h>
struct dqm;
struct ops { int (*stop)(struct dqm *); };
struct dqm { struct ops ops; int result; int visits; };
struct kfd_node { struct dqm *dqm; };
struct kfd_dev { bool init_complete; int num_nodes; struct kfd_node **nodes; int process_suspends; int halt_result; int halt_visits; };
struct amdgpu_device { struct { struct kfd_dev *dev; } kfd; bool in_s0ix; };
static int stop(struct dqm *d) { d->visits++; return d->result; }
static void kgd2kfd_suspend_process(struct kfd_dev *k) { k->process_suspends++; }
static int kgd2kfd_stop_sched_all_nodes(struct kfd_dev *k) { k->halt_visits++; return k->halt_result; }
int kgd2kfd_suspend(struct kfd_dev *kfd, bool suspend_proc)
{
	struct kfd_node *node;
	int i, r, ret = 0;

	if (!kfd->init_complete)
		return 0;

	if (suspend_proc)
		kgd2kfd_suspend_process(kfd);

	for (i = 0; i < kfd->num_nodes; i++) {
		node = kfd->nodes[i];
		r = node->dqm->ops.stop(node->dqm);
		if (r && !ret)
			ret = r;
	}
	return ret;
}
int amdgpu_amdkfd_suspend(struct amdgpu_device *adev, bool suspend_proc)
{
	if (!adev->kfd.dev)
		return 0;
	if (adev->in_s0ix)
		return kgd2kfd_stop_sched_all_nodes(adev->kfd.dev);
	return kgd2kfd_suspend(adev->kfd.dev, suspend_proc);
}
int main(void) {
 const int errors[] = {0,-EIO,-ETIMEDOUT}; unsigned cases=0;
 struct dqm d[3]; struct kfd_node n[3]={{&d[0]},{&d[1]},{&d[2]}};
 struct kfd_node *nodes[]={&n[0],&n[1],&n[2]};
 struct kfd_dev k={.num_nodes=3,.nodes=nodes};
 struct amdgpu_device a={.kfd={&k}};
 for(int init=0;init<2;init++) for(int proc=0;proc<2;proc++)
 for(int i=0;i<3;i++) for(int j=0;j<3;j++) for(int l=0;l<3;l++) {
   d[0]=(struct dqm){{stop},errors[i],0}; d[1]=(struct dqm){{stop},errors[j],0}; d[2]=(struct dqm){{stop},errors[l],0};
   k.init_complete=init; k.process_suspends=0; k.halt_visits=0; a.in_s0ix=false;
   int expect=init?(errors[i]?errors[i]:errors[j]?errors[j]:errors[l]):0;
   assert(amdgpu_amdkfd_suspend(&a,proc)==expect);
   for(int m=0;m<3;m++) assert(d[m].visits==init);
   assert(k.process_suspends==(init&&proc)); assert(!k.halt_visits); cases++;
 }
 a.in_s0ix=true; for(int i=0;i<3;i++){k.halt_result=errors[i];k.halt_visits=0;assert(amdgpu_amdkfd_suspend(&a,true)==errors[i]);assert(k.halt_visits==1);cases++;}
 a.kfd.dev=NULL; assert(amdgpu_amdkfd_suspend(&a,true)==0);cases++;
 printf("%u/112 isolated wrapper scenarios PASS\n", cases); assert(cases==112);
}
