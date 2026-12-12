#!/usr/bin/env python3
"""Compile the separate DRM retirement candidate stack, never install or run it.

The full existing KFD/ROCr qualification profile is unchanged. This profile
isolates the exact new DRM native candidates from unqualified KFD combinations.
"""
import argparse
import json
import shutil
from pathlib import Path

from gfx803_native_rfc_stage import stage, digest, verify_staged_tree
from gfx803_native_qualification_build import checkpoint, run_phase

AMD = "drivers/gpu/drm/amd/amdgpu/"
OBJECTS = tuple(AMD + n + ".o" for n in (
    "amdgpu_ids", "amdgpu_kms", "amdgpu_cs", "amdgpu_vm",
    "amdgpu_vm_sdma", "amdgpu_fence", "amdgpu_ib", "amdgpu_job",
    "amdgpu_object", "amdgpu_vm_pt", "amdgpu_ttm", "amdgpu_trace_points",
    "gmc_v8_0", "amdgpu_gmc", "gfx_v8_0", "sdma_v3_0",
    "amdgpu_vm_tlb_fence", "amdgpu_device",
    "amdgpu_amdkfd_gpuvm")) + (
    "drivers/dma-buf/dma-fence.o",
    "drivers/dma-buf/dma-fence-array.o",
    "drivers/dma-buf/st-dma-fence.o",
    "drivers/gpu/drm/scheduler/sched_entity.o",
    "drivers/gpu/drm/ttm/ttm_device.o",
    "drivers/gpu/drm/ttm/ttm_bo.o",
    "drivers/gpu/drm/ttm/ttm_bo_util.o",
    "drivers/gpu/drm/ttm/ttm_resource.o",
    "drivers/gpu/drm/amd/amdkfd/kfd_process.o",
    "drivers/gpu/drm/amd/amdkfd/kfd_chardev.o",
    "drivers/gpu/drm/amd/amdkfd/kfd_device_queue_manager.o",
    "drivers/gpu/drm/amd/amdkfd/kfd_svm.o",
)

def validate_object_coverage(staged, objects=OBJECTS):
    """Every directly patched C translation unit must be built.

    Header consumers and unmodified native dependencies still require
    linked-build qualification. This check does not certify physical safety.
    """
    touched = staged["output_sha256"]
    if not touched:
        raise ValueError("empty staged postimage inventory")
    expected = {str(Path(path).with_suffix(".o")) for path in touched
                if path.endswith(".c")}
    if not expected:
        raise ValueError("no patched C translation units")
    targets = set(objects)
    if len(targets) != len(objects):
        raise ValueError("duplicate native object target")
    missing = expected - targets
    if missing:
        raise ValueError("missing patched C object targets: " +
                         ", ".join(sorted(missing)))
    return sorted(expected)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--linux-source", required=True, type=Path)
    p.add_argument("--kernel-config", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--phase-timeout", type=int, default=90)
    a = p.parse_args()
    if a.jobs < 1 or a.phase_timeout < 1:
        p.error("positive jobs and timeout required")
    source = a.linux_source.resolve(strict=True)
    config = a.kernel_config.resolve(strict=True)
    root = a.out.resolve()
    if root.exists() or root == source or source in root.parents:
        p.error("fresh output outside source required")
    if not (source / "Makefile").is_file():
        p.error("complete local kernel source tree required")
    root.mkdir(parents=True)
    state = dict(schema=1, profile="drm-retirement-only", phases=[],
                 deployment_authorized=False, gpu_executed=False,
                 physical_retirement_certified=False, same_boot_admitted=False,
                 build_pass=False, kernel_linked=False, kunit_executed=False,
                 kernel_config_sha256=digest(config))
    checkpoint(root, state)
    try:
        ls = root / "linux-source"
        kb = root / "linux-build"
        state["linux_stage"] = stage("linux", source, ls, full_tree=True,
                                    drm_retirement=True)
        state["patched_c_objects"] = validate_object_coverage(state["linux_stage"])
        checkpoint(root, state)
        kb.mkdir()
        shutil.copy2(config, kb / ".config")
        if digest(kb / ".config") != state["kernel_config_sha256"]:
            raise RuntimeError("kernel configuration changed before copying")
        make = ["make", "-C", ls, "O=" + str(kb), "-j" + str(a.jobs)]
        run_phase(root, state, "kernel-config", make + ["olddefconfig"], a.phase_timeout)
        effective = (kb / ".config").read_text().splitlines()
        if ("CONFIG_HSA_AMD=y" not in effective or
            "CONFIG_DRM_AMDGPU_USERPTR=y" not in effective or
            "CONFIG_HSA_AMD_SVM=y" not in effective or
            "CONFIG_KUNIT=y" not in effective or
            not any(k in effective for k in ("CONFIG_DMABUF_KUNIT_TEST=y",
                                             "CONFIG_DMABUF_KUNIT_TEST=m")) or
            not any(k in effective for k in ("CONFIG_DRM_AMDGPU=y",
                                             "CONFIG_DRM_AMDGPU=m"))):
            raise ValueError("supply a build config enabling HSA AMD, HSA SVM, AMDGPU USERPTR and DMA-BUF KUnit")
        state["effective_config_sha256"] = digest(kb / ".config")
        checkpoint(root, state)
        run_phase(root, state, "kernel-prepare", make + ["prepare"], a.phase_timeout)
        for target in OBJECTS:
            run_phase(root, state, Path(target).stem, make + [target], a.phase_timeout)
            artifact = kb / target
            if not artifact.is_file() or not artifact.stat().st_size:
                raise RuntimeError("missing native object " + target)
            state.setdefault("artifacts", {})[target] = digest(artifact)
            checkpoint(root, state)
        for rel, sha in state["linux_stage"]["output_sha256"].items():
            if digest(ls / rel) != sha:
                raise RuntimeError("staged postimage changed during build: " + rel)
        if digest(kb / ".config") != state["effective_config_sha256"]:
            raise RuntimeError("effective config changed during build")
        state["linux_full_tree_verified"] = verify_staged_tree(ls, state["linux_stage"])
        state["build_pass"] = True
        state["scope"] = "targeted native object compilation, no linked kernel or KUnit execution"
    except BaseException as exc:
        state["error"] = type(exc).__name__ + ": " + str(exc)
        raise
    finally:
        checkpoint(root, state)

if __name__ == "__main__":
    main()
