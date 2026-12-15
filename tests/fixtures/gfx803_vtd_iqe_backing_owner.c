#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#define READ_ONCE(x) (x)
#define pr_err(...) ((void)0)
struct list_head { struct list_head *next; };
struct q_inval { bool unresolved_iqe; void *desc; int *desc_status; struct list_head retired_link; uint64_t retired_reg_phys; };
struct intel_iommu { struct q_inval *qi; uint64_t reg_phys; };
static struct list_head qi_unresolved_storage;
static int qi_unresolved_storage_lock;
static unsigned freed, retained, locked;
static void *expected_desc, *expected_status, *expected_qi;
#define spin_lock_irqsave(lock,flags) do { assert((lock)==&qi_unresolved_storage_lock&&!locked); locked=1; (flags)=1; } while(0)
#define spin_unlock_irqrestore(lock,flags) do { assert((lock)==&qi_unresolved_storage_lock&&locked&&(flags)==1); locked=0; } while(0)
static void list_add_tail(struct list_head *entry,struct list_head *head) { assert(locked&&head==&qi_unresolved_storage); entry->next=head->next; head->next=entry; ++retained; }
static void iommu_free_pages(void *p) { assert(!locked&&p==expected_desc&&freed==0); ++freed; }
static void kfree(void *p) { assert(!locked&&((freed==1&&p==expected_status)||(freed==2&&p==expected_qi))); ++freed; }
#include "leaf.inc"
int main(void) {
    unsigned desc[2]={0}, clean_desc=0; int status[2]={0}, clean_status=0;
    struct q_inval q[2]={{.unresolved_iqe=true,.desc=&desc[0],.desc_status=&status[0]},{.unresolved_iqe=true,.desc=&desc[1],.desc_status=&status[1]}};
    struct intel_iommu im={0};
    assert(!qi_has_unresolved_iqe(NULL)&&!qi_has_unresolved_iqe(&im));
    qi_release_storage(&im); assert(!freed&&!retained);
    for(unsigned i=0;i<2;i++) {
        im.qi=&q[i]; im.reg_phys=0x1000+0x1000*i; assert(qi_has_unresolved_iqe(&im));
        qi_release_storage(&im); assert(!im.qi&&!locked&&!freed&&retained==i+1);
        assert(q[i].desc==&desc[i]&&q[i].desc_status==&status[i]&&q[i].retired_reg_phys==im.reg_phys);
        qi_release_storage(&im); assert(retained==i+1);
    }
    assert(qi_unresolved_storage.next==&q[1].retired_link&&q[1].retired_link.next==&q[0].retired_link);
    struct q_inval clean={.desc=&clean_desc,.desc_status=&clean_status};
    expected_desc=&clean_desc; expected_status=&clean_status; expected_qi=&clean;
    im.qi=&clean; assert(!qi_has_unresolved_iqe(&im)); qi_release_storage(&im);
    assert(freed==3&&!im.qi&&retained==2&&!locked);
    qi_release_storage(&im); assert(freed==3&&retained==2);
    puts("null, two retained owners, repeated release, clean release PASS");
}
