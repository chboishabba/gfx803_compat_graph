#!/usr/bin/env python3
"""Offline source-bound recovery lifecycle audit; no driver modifications."""
import argparse
import hashlib
import json
from pathlib import Path
from gfx803_gfx8_reset_order_audit import function_body, order_of

FILES={
 "device":"amdgpu/amdgpu_device.c",
 "queue":"amdkfd/kfd_device_queue_manager.c",
 "kfd":"amdkfd/kfd_device.c",
 "bridge":"amdgpu/amdgpu_amdkfd.c",
}
BLOBS={
 "device":"9269e780feb730d881697b0663318718c777d98a",
 "queue":"4594824985e1eff3cb1cde0726553b25ad1bab3e",
 "kfd":"586e640f13dcec27ed1d8da3ddc19f7fa4875e99",
 "bridge":"ca5860e493a605306a7668808a37f22e33196df9",
}
def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def audit(src):
    start=function_body(src["queue"],"start_cpsch")
    stop=function_body(src["queue"],"stop_cpsch")
    execute=function_body(src["queue"],"execute_queues_cpsch")
    recover=function_body(src["device"],"amdgpu_device_gpu_recover")
    resume=function_body(src["device"],"amdgpu_device_gpu_resume")
    post=function_body(src["kfd"],"kgd2kfd_post_reset")
    bridge=function_body(src["bridge"],"amdgpu_amdkfd_post_reset")
    return {
      "start_mapping_before_hang_buffer":order_of(start,"execute_queues_cpsch(","dqm->detect_hang_info = kzalloc("),
      "stop_unmap_before_free":order_of(stop,"unmap_queues_cpsch(","kfd_gtt_sa_free("),
      "stop_return_after_free":order_of(stop,"kfd_gtt_sa_free(","return ret;"),
      "stop_unmap_return_captured":"ret = unmap_queues_cpsch(" in stop,
      "execute_read_trylock":"down_read_trylock(" in execute,
      "execute_unmap_before_map":order_of(execute,"unmap_queues_cpsch(","map_queues_cpsch(dqm);"),
      "post_reset_start_before_unlock":order_of(post,"kfd_resume(","--kfd_locked"),
      "post_reset_early_error":"if (ret)" in post and "return ret;" in post,
      "bridge_propagates":"r = kgd2kfd_post_reset(" in bridge and "return r;" in bridge,
      "resume_bare_post_reset_call":any(x.strip().startswith("amdgpu_amdkfd_post_reset(") for x in resume.splitlines()),
      "scheduler_before_resume":order_of(recover,"amdgpu_device_sched_resume(","amdgpu_device_gpu_resume("),
      "resume_before_reset_unlock":order_of(recover,"amdgpu_device_gpu_resume(","amdgpu_device_recovery_put_reset_lock("),
      "scope":"lexical source audit, not CFG or DMA retirement proof"
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    src={}; ids={}
    for k,v in FILES.items():
        raw=(a.source/"drivers/gpu/drm/amd"/v).read_bytes()
        ids[k]=blob(raw)
        src[k]=raw.decode()
    result=dict(schema=1,source_blobs=ids,reference_blobs=BLOBS,
                exact_reference_match=ids==BLOBS,findings=audit(src),
                kernel_build_proven=False,gpu_executed=False)
    with a.out.open("x") as f: json.dump(result,f,indent=2); f.write("\n")
    return 0 if ids==BLOBS else 2
if __name__=="__main__": raise SystemExit(main())
