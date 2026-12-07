#!/usr/bin/env python3
"""CPU-only full native qualification build. No installation or GPU execution.

The caller supplies exact local source trees (including donor prerequisites),
the deployed kernel configuration, and any necessary ROCm compiler paths.
Builds the joined candidate profile, not an authorized deployment series.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import time

from gfx803_native_rfc_stage import stage, digest


def checkpoint(root, state):
    tmp = root / ".native-build-receipt.tmp"
    tmp.write_text(json.dumps(state, sort_keys=True, indent=2) + "\n")
    tmp.replace(root / "native-build-receipt.json")


def run_phase(root, state, name, cmd, timeout):
    log = root / (name + ".log")
    rec = {"phase": name, "command": [str(v) for v in cmd],
           "log": log.name, "status": "running"}
    state["phases"].append(rec)
    checkpoint(root, state)
    started = time.monotonic()
    try:
        with log.open("wb") as out:
            with subprocess.Popen(rec["command"], stdout=out,
                                  stderr=subprocess.STDOUT,
                                  start_new_session=True) as proc:
                try:
                    rc = proc.wait(timeout=timeout)
                except BaseException:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    proc.wait()
                    raise
        rec["returncode"] = rc
        rec["status"] = "pass" if rc == 0 else "fail"
        if rc:
            raise RuntimeError(name + " failed; see " + str(log))
    except BaseException as exc:
        rec["status"] = "fail"
        rec["error"] = type(exc).__name__ + ": " + str(exc)
        raise
    finally:
        rec["seconds"] = round(time.monotonic() - started, 3)
        if log.is_file():
            rec["log_sha256"] = digest(log)
        checkpoint(root, state)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--linux-source", required=True, type=Path)
    p.add_argument("--rocr-source", required=True, type=Path)
    p.add_argument("--kernel-config", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--phase-timeout", type=int, default=3600)
    p.add_argument("--rocr-cmake-arg", action="append", default=[])
    a = p.parse_args()
    if a.jobs < 1 or a.phase_timeout < 1:
        p.error("positive jobs and phase timeout required")
    linux = a.linux_source.resolve(strict=True)
    rocr = a.rocr_source.resolve(strict=True)
    cfg = a.kernel_config.resolve(strict=True)
    root = a.out.resolve()
    if any(root == src or src in root.parents for src in (linux, rocr)):
        p.error("output must be outside both source trees")
    if root.exists():
        p.error("refuse to overwrite output")
    if not (linux / "Makefile").is_file() or not (
        rocr / "projects/rocr-runtime/CMakeLists.txt").is_file():
        p.error("complete native source trees required")
    root.mkdir(parents=True)
    state = {"schema": 1, "profile": "qualification-only",
             "deployment_authorized": False, "gpu_executed": False,
             "physical_retirement_certified": False,
             "deployed_source_equivalence": False,
             "build_pass": False, "phases": [],
             "kernel_config_sha256": digest(cfg)}
    checkpoint(root, state)
    try:
        ls = root / "linux-source"
        rs = root / "rocr-source"
        state["linux_stage"] = stage("linux", linux, ls, full_tree=True,
                                     qualification=True)
        checkpoint(root, state)
        state["rocr_stage"] = stage("rocr", rocr, rs, full_tree=True,
                                    qualification=True)
        checkpoint(root, state)
        kb = root / "linux-build"
        rb = root / "rocr-build"
        kb.mkdir()
        shutil.copy2(cfg, kb / ".config")
        make = ["make", "-C", ls, "O=" + str(kb), "-j" + str(a.jobs)]
        run_phase(root, state, "kernel-config", make + ["olddefconfig"],
                  a.phase_timeout)
        effective = (kb / ".config").read_text().splitlines()
        required = ("CONFIG_HSA_AMD=y", "CONFIG_HMM_MIRROR=y",
                    "CONFIG_DRM_AMDGPU_USERPTR=y", "CONFIG_PCI=y",
                    "CONFIG_IOMMU_API=y", "CONFIG_INTEL_IOMMU=y")
        missing = [k for k in required if k not in effective]
        if not any(k in effective for k in
                   ("CONFIG_DRM_AMDGPU=y", "CONFIG_DRM_AMDGPU=m")):
            missing.append("CONFIG_DRM_AMDGPU=y/m")
        state["effective_config_sha256"] = digest(kb / ".config")
        if missing:
            raise RuntimeError("missing native config: " + ", ".join(missing))
        run_phase(root, state, "kernel-build", make + ["all"],
                  a.phase_timeout)
        if "CONFIG_MODULES=y" in effective:
            run_phase(root, state, "kernel-modules", make + ["modules"],
                      a.phase_timeout)
        # Use the actual native top-level ROCr build, including HSAKMT.
        run_phase(root, state, "rocr-config",
                  ["cmake", "-S", rs / "projects/rocr-runtime", "-B", rb,
                   "-DBUILD_ROCR=ON", "-DBUILD_SHARED_LIBS=ON",
                   "-DEXPORT_TO_USER_PACKAGE_REGISTRY=OFF",
                   *a.rocr_cmake_arg], a.phase_timeout)
        run_phase(root, state, "rocr-build",
                  ["cmake", "--build", rb, "--parallel", a.jobs,
                   "--target", "hsakmt", "hsa-runtime64"], a.phase_timeout)
        gpu_module = kb / "drivers/gpu/drm/amd/amdgpu/amdgpu.ko"
        kernel_binary = gpu_module if "CONFIG_DRM_AMDGPU=m" in effective else kb / "vmlinux"
        iommu_objects = [kb / "drivers/iommu/iommu.o",
                         kb / "drivers/iommu/intel/iommu.o"]
        if not all(v.is_file() for v in iommu_objects):
            raise RuntimeError("terminal isolation producer objects not built")
        artifacts = [kernel_binary, *iommu_objects,
                     *rb.glob("libhsakmt/archive/libhsakmt.a"),
                     *rb.glob("rocr/lib/libhsa-runtime64.so.*")]
        if not kernel_binary.is_file() or not any(
                v.name == "libhsakmt.a" for v in artifacts) or not any(
                v.name.startswith("libhsa-runtime64.so.") for v in artifacts):
            raise RuntimeError("expected linked native artifacts missing")
        state["artifacts"] = {str(v.relative_to(root)): digest(v)
                              for v in artifacts if v.is_file()}
        state["build_pass"] = True
    except BaseException as exc:
        state["error"] = type(exc).__name__ + ": " + str(exc)
        raise
    finally:
        checkpoint(root, state)


if __name__ == "__main__":
    main()
