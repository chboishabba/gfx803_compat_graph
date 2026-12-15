#define _GNU_SOURCE
#include <stdint.h>
#include <stdbool.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <fcntl.h>
typedef uint64_t HSAuint64; typedef uint32_t HSAuint32; typedef int HSAKMT_STATUS;
#define PAGE_SHIFT 12
#define HSAKMT_STATUS_SUCCESS 0
#define HSAKMT_STATUS_INVALID_PARAMETER 1
#define HSAKMT_STATUS_ERROR 2
#define AMDKFD_IOC_EXPORT_DMABUF 1
#define AMDKFD_IOC_IPC_EXPORT_HANDLE 2
#define VOID_PTRS_SUB(a,b) ((uintptr_t)(a)-(uintptr_t)(b))
typedef int HsaApertureInfo;
typedef struct { unsigned char ShareHandle[8]; int ApeInfo; unsigned SizeInPages,ExportGpuId; } HsaSharedMemoryStruct;
typedef HsaSharedMemoryStruct HsaSharedMemoryHandle;
typedef struct { int fmm_mutex; } manageable_aperture_t;
typedef struct { int retirement_error; unsigned handle_num; uint64_t handles[1]; void *start; uint64_t size; unsigned node_id; struct { unsigned Value; } mflags; } vm_object_t;
struct gpu { unsigned gpu_id; };
struct hsa_kfd_fmm_context { struct gpu *first_gpu_mem; };
typedef struct { int fd; struct hsa_kfd_fmm_context *fmm_context; } HsaKFDContext;
struct kfd_ioctl_export_dmabuf_args { uint64_t handle; unsigned flags; int dmabuf_fd; };
struct kfd_ioctl_ipc_export_handle_args { uint64_t handle; unsigned gpu_id,flags; unsigned char share_handle[8]; };
static manageable_aperture_t ap;
static vm_object_t object;
static bool present,aperture_present,hsakmt_is_dgpu,iofail,nodefail,require_lock;
static unsigned node_gpu,io_calls,unlocked_exports;
static void pthread_mutex_lock(int *x){assert(!*x);*x=1;}
static void pthread_mutex_unlock(int *x){assert(*x);*x=0;}
static HsaSharedMemoryStruct *to_hsa_shared_memory_struct(HsaSharedMemoryHandle *h){return h;}
static manageable_aperture_t *fmm_find_aperture(struct hsa_kfd_fmm_context *c,void *a,HsaApertureInfo *i){(void)c;(void)a;*i=17;return aperture_present?&ap:NULL;}
static vm_object_t *vm_find_object_by_address_range(manageable_aperture_t *a,void *p){(void)p;assert(a->fmm_mutex);return present?&object:NULL;}
static vm_object_t *vm_find_object_by_address(manageable_aperture_t *a,void *p,int z){(void)z;return vm_find_object_by_address_range(a,p);}
static int hsakmt_validate_nodeid(HsaKFDContext *c,unsigned n,unsigned *g){(void)c;(void)n;*g=node_gpu;return nodefail?3:0;}
static int hsakmt_ioctl(int fd,int cmd,void *p){(void)fd;io_calls++;if(!ap.fmm_mutex)unlocked_exports++;if(require_lock)assert(ap.fmm_mutex);if(iofail)return -1;if(cmd==1){struct kfd_ioctl_export_dmabuf_args *a=p;a->dmabuf_fd=42;}else{struct kfd_ioctl_ipc_export_handle_args *a=p;memset(a->share_handle,7,8);}return 0;}
#define hsakmt_fmm_export_dma_buf_fd old_export
#define hsakmt_fmm_share_memory old_share
#include "old.c"
#undef hsakmt_fmm_export_dma_buf_fd
#undef hsakmt_fmm_share_memory
#include "new.c"
int main(void){struct gpu gpu={9};struct hsa_kfd_fmm_context f={&gpu};HsaKFDContext ctx={0,&f}; unsigned tested=0; uint64_t offsets[]={0,1,4096,4097,UINT64_MAX};uint64_t sizes[]={0,1,4096,4097,UINT64_MAX};
object=(vm_object_t){.handle_num=1,.handles={7},.start=(void*)4096,.size=4096};present=aperture_present=true;int fd=-1;uint64_t off=0;HsaSharedMemoryHandle sh={0};assert(!old_export(&ctx,(void*)4096,1,&fd,&off));assert(!old_share(&ctx,(void*)4096,4096,&sh));assert(unlocked_exports==2);require_lock=true;unlocked_exports=0;
for(unsigned m=0;m<128;m++)for(unsigned a=0;a<5;a++)for(unsigned b=0;b<5;b++){
 present=!!(m&1);aperture_present=!!(m&2);object.retirement_error=(m&4)?-1:0;object.handle_num=(m&8)?1:0;object.handles[0]=(m&16)?7:0;iofail=!!(m&32);nodefail=!!(m&64); uint64_t off0=offsets[a],len=sizes[b]; fd=-1;off=99;io_calls=0;
 bool admitted=present&&aperture_present&&!object.retirement_error&&object.handle_num&&object.handles[0]; bool range=off0<=4096&&len<=4096-off0;void *addr=(void*)(uintptr_t)(4096+off0);int r=hsakmt_fmm_export_dma_buf_fd(&ctx,addr,len,&fd,&off);
 assert(!ap.fmm_mutex);assert(io_calls==(unsigned)(admitted&&range)); assert(r==(!admitted||!range?1:iofail?2:0));assert(r?(fd==-1&&off==99):(fd==42&&off==off0));tested++;
 for(unsigned k=0;k<8;k++){hsakmt_is_dgpu=!!(k&1);node_gpu=(k&2)?5:0;f.first_gpu_mem=(k&4)?&gpu:NULL;memset(&sh,0,sizeof(sh));io_calls=0;bool inrange=len<(1ULL<<44);bool nodeok=!nodefail;bool fallback=node_gpu||!hsakmt_is_dgpu||f.first_gpu_mem;int expected=!admitted||!inrange?1:!nodeok?3:!fallback||iofail?2:0;r=hsakmt_fmm_share_memory(&ctx,(void*)4096,len,&sh);assert(r==expected&&!ap.fmm_mutex);assert(io_calls==(unsigned)(admitted&&inrange&&nodeok&&fallback));assert(r?sh.ShareHandle[0]==0:sh.ShareHandle[0]==7);tested++;}
}
assert(!unlocked_exports);printf("%u cases; 2 old unlocked exports; corrected zero; PASS\n",tested);return 0;}
