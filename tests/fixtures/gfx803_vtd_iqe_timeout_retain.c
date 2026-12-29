/* CPU-only exact ring reclamation leaf. Not a hardware wait proof. */
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#define QI_LENGTH 256
#define QI_FREE 0
#define QI_IN_USE 1
#define QI_DONE 2
struct q_inval { int desc_status[QI_LENGTH]; int free_tail, free_head, free_cnt; };
static inline void reclaim_free_desc(struct q_inval *qi)
{
    while (qi->desc_status[qi->free_tail] == QI_FREE && qi->free_tail != qi->free_head) {
        qi->free_tail = (qi->free_tail + 1) % QI_LENGTH;
        qi->free_cnt++;
    }
}
static void consume(struct q_inval *qi,int index,int count,bool unresolved_iqe)
{
    int i;
#include "qi_leaf.inc"
}
int main(void)
{
    unsigned controls=0;
    for(int index=0;index<QI_LENGTH;index++) for(int count=1;count<=QI_LENGTH-3;count++) {
        for(int failed=0;failed<=1;failed++) {
            struct q_inval q={0};
            int before=(index+QI_LENGTH-1)%QI_LENGTH,wait=(index+count)%QI_LENGTH;
            q.free_tail=before; q.free_head=(wait+1)%QI_LENGTH; q.free_cnt=QI_LENGTH-count-2;
            for(int i=0;i<=count;i++) q.desc_status[(index+i)%QI_LENGTH]=QI_IN_USE;
            if(!failed) q.desc_status[wait]=QI_DONE;
            consume(&q,index,count,failed);
            if(failed) {
                assert(q.free_tail==index&&q.free_cnt==QI_LENGTH-count-1);
                q.desc_status[wait]=QI_DONE; /* late hardware write */
                reclaim_free_desc(&q);
                assert(q.free_tail==index&&q.free_cnt==QI_LENGTH-count-1);
                for(int i=0;i<count;i++) assert(q.desc_status[(index+i)%QI_LENGTH]==QI_IN_USE);
            } else assert(q.free_tail==q.free_head&&q.free_cnt==QI_LENGTH);
            ++controls;
        }
    }
    printf("%u contiguous ring reclamation controls PASS\n",controls);
}
