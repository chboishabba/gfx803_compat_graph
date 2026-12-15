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

from gfx803_native_rfc_stage import stage, digest, verify_staged_tree
from gfx803_link_continuity import require_object_continuity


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


def patched_c_objects(staged):
    """Native translation units directly changed by the staged series."""
    paths = staged['output_sha256']
    if not paths:
        raise ValueError('empty staged postimage inventory')
    objects = []
    for rel in paths:
        p = Path(rel)
        if p.is_absolute() or '..' in p.parts or str(p) != rel:
            raise ValueError('invalid staged path: ' + rel)
        if p.suffix == '.c':
            objects.append(str(p.with_suffix('.o')))
    if not objects or len(set(objects)) != len(objects):
        raise ValueError('missing or duplicate patched C object targets')
    return sorted(objects)


def kernel_artifacts(root, staged, objects, config_sha, *, linked, modular):
    """Bind object and optional link evidence to unchanged staged inputs."""
    ls, kb = root / 'linux-source', root / 'linux-build'
    if objects != patched_c_objects(staged):
        raise ValueError('patched C coverage mismatch')
    for rel, sha in staged['output_sha256'].items():
        if digest(ls / rel) != sha:
            raise RuntimeError('staged postimage changed during build: ' + rel)
    if digest(kb / '.config') != config_sha:
        raise RuntimeError('effective config changed during build')
    targets = list(objects)
    if linked:
        targets.append('vmlinux')
        if modular:
            targets.append('drivers/gpu/drm/amd/amdgpu/amdgpu.ko')
    result = {}
    for rel in targets:
        path = kb / rel
        if not path.is_file() or not path.stat().st_size:
            raise RuntimeError('missing or empty native artifact: ' + rel)
        result[str(path.relative_to(root))] = digest(path)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--linux-source", required=True, type=Path)
    p.add_argument("--rocr-source", type=Path)
    p.add_argument("--linux-only", action="store_true", help="qualify joined Linux profile without ROCr")
    p.add_argument("--objects-only", action="store_true", help="compile all directly changed C objects; no linkage; requires --linux-only")
    p.add_argument("--kernel-config", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--phase-timeout", type=int, help="per phase; default 90 s for objects-only, 3600 s otherwise")
    p.add_argument("--rocr-cmake-arg", action="append", default=[])
    a = p.parse_args()
    if a.objects_only and not a.linux_only:
        p.error("--objects-only requires --linux-only")
    if a.linux_only and a.rocr_source is not None:
        p.error("--linux-only does not accept --rocr-source")
    if not a.linux_only and a.rocr_source is None:
        p.error("--rocr-source required unless --linux-only")
    if a.phase_timeout is None:
        a.phase_timeout = 90 if a.objects_only else 3600
    if a.jobs < 1 or a.phase_timeout < 1:
        p.error("positive jobs and phase timeout required")
    linux = a.linux_source.resolve(strict=True)
    rocr = a.rocr_source.resolve(strict=True) if a.rocr_source else None
    cfg = a.kernel_config.resolve(strict=True)
    root = a.out.resolve()
    if any(root == src or src in root.parents for src in (linux, rocr) if src is not None):
        p.error("output must be outside both source trees")
    if root.exists():
        p.error("refuse to overwrite output")
    if not (linux / "Makefile").is_file() or (rocr is not None and not (
        rocr / "projects/rocr-runtime/CMakeLists.txt").is_file()):
        p.error("complete native source trees required")
    root.mkdir(parents=True)
    state = {"schema": 1, "profile": "qualification-only",
             "deployment_authorized": False, "gpu_executed": False,
             "physical_retirement_certified": False,
             "deployed_source_equivalence": False,
             "build_pass": False, "linux_objects_pass": False,
             "kernel_linked": False, "rocr_build_pass": False,
             "same_boot_admitted": False, "kunit_executed": False,
             "scope": ("linux-objects-only" if a.objects_only else
                       "linux-linked-only" if a.linux_only else "linux-and-rocr-linked"),
             "phases": [],
             "kernel_config_sha256": digest(cfg)}
    checkpoint(root, state)
    try:
        ls = root / "linux-source"
        rs = root / "rocr-source"
        state["linux_stage"] = stage("linux", linux, ls, full_tree=True,
                                     qualification=True)
        checkpoint(root, state)
        if rocr is not None:
            state["rocr_stage"] = stage("rocr", rocr, rs, full_tree=True,
                                        qualification=True)
            checkpoint(root, state)
        kb = root / "linux-build"
        rb = root / "rocr-build"
        kb.mkdir()
        shutil.copy2(cfg, kb / ".config")
        if digest(kb / ".config") != state["kernel_config_sha256"]:
            raise RuntimeError("kernel configuration changed before copying")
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
        objects = patched_c_objects(state["linux_stage"])
        state["patched_c_objects"] = objects
        checkpoint(root, state)
        run_phase(root, state, "kernel-prepare", make + ["prepare"], a.phase_timeout)
        for target in objects:
            make_target = ("drivers/gpu/drm/amd/amdgpu/../" + target[len("drivers/gpu/drm/amd/"):]) if (target.startswith("drivers/gpu/drm/amd/") and not target.startswith("drivers/gpu/drm/amd/amdgpu/")) else target
            run_phase(root, state, "obj-" + target.replace("/", "_"), make + [make_target],
                      a.phase_timeout)
            artifact = kb / target
            if not artifact.is_file() or not artifact.stat().st_size:
                raise RuntimeError("missing or empty native artifact: " + target)
            state.setdefault("artifacts", {})[str(artifact.relative_to(root))] = digest(artifact)
            checkpoint(root, state)
        state["object_phase_artifacts"] = dict(state["artifacts"])
        state["object_inventory_artifacts"] = kernel_artifacts(
            root, state["linux_stage"], objects, state["effective_config_sha256"],
            linked=False, modular=False)
        require_object_continuity(state["object_phase_artifacts"],
                                  state["object_inventory_artifacts"])
        state["artifacts"] = dict(state["object_inventory_artifacts"])
        state["linux_full_tree_verified"] = verify_staged_tree(ls, state["linux_stage"])
        state["linux_objects_pass"] = True
        checkpoint(root, state)
        if not a.objects_only:
            state["pre_link_artifacts"] = dict(state["artifacts"])
            run_phase(root, state, "kernel-build", make + ["all"], a.phase_timeout)
            state["kernel_build_artifacts"] = kernel_artifacts(
                root, state["linux_stage"], objects, state["effective_config_sha256"],
                linked=True, modular=False)
            require_object_continuity(state["pre_link_artifacts"],
                                      state["kernel_build_artifacts"])
            if "CONFIG_MODULES=y" in effective:
                run_phase(root, state, "kernel-modules", make + ["modules"],
                          a.phase_timeout)
            state["post_link_artifacts"] = kernel_artifacts(
                root, state["linux_stage"], objects, state["effective_config_sha256"],
                linked=True, modular="CONFIG_DRM_AMDGPU=m" in effective)
            require_object_continuity(state["kernel_build_artifacts"],
                                      state["post_link_artifacts"])
            state["linux_full_tree_verified"] = verify_staged_tree(ls, state["linux_stage"])
            state["artifacts"] = dict(state["post_link_artifacts"])
            state["kernel_linked"] = True
            checkpoint(root, state)
        if rocr is not None:
            # Use actual native top-level ROCr build, including HSAKMT.
            run_phase(root, state, "rocr-config",
                      ["cmake", "-S", rs / "projects/rocr-runtime", "-B", rb,
                       "-DBUILD_ROCR=ON", "-DBUILD_SHARED_LIBS=ON",
                       "-DEXPORT_TO_USER_PACKAGE_REGISTRY=OFF",
                       *a.rocr_cmake_arg], a.phase_timeout)
            run_phase(root, state, "rocr-build",
                      ["cmake", "--build", rb, "--parallel", a.jobs,
                       "--target", "hsakmt", "hsa-runtime64"], a.phase_timeout)
            artifacts = [*rb.glob("libhsakmt/archive/libhsakmt.a"),
                         *rb.glob("rocr/lib/libhsa-runtime64.so.*")]
            if not any(v.name == "libhsakmt.a" and v.is_file() and v.stat().st_size
                       for v in artifacts) or not any(
                       v.name.startswith("libhsa-runtime64.so.") and v.is_file() and v.stat().st_size
                       for v in artifacts):
                raise RuntimeError("expected linked ROCr artifacts missing")
            for rel, sha in state["rocr_stage"]["output_sha256"].items():
                if digest(rs / rel) != sha:
                    raise RuntimeError("ROCr staged postimage changed during build: " + rel)
            state["artifacts"].update({str(v.relative_to(root)): digest(v)
                                       for v in artifacts if v.is_file()})
            state["rocr_full_tree_verified"] = verify_staged_tree(rs, state["rocr_stage"])
            state["rocr_build_pass"] = True
        state["build_pass"] = True
    except BaseException as exc:
        state["error"] = type(exc).__name__ + ": " + str(exc)
        raise
    finally:
        checkpoint(root, state)


if __name__ == "__main__":
    main()
