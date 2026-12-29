#!/usr/bin/env python3
"""Continue a joined objects-only build in place, CPU only; never install."""
import argparse
import fcntl
import json
from pathlib import Path
import shutil

from gfx803_native_rfc_stage import ROOT, MANIFEST, digest, verify_staged_tree
from gfx803_native_qualification_build import checkpoint, run_phase, patched_c_objects
from gfx803_drm_qualification_link import elf_artifact, require
from gfx803_link_continuity import require_object_continuity


def validate(prior):
    path = prior / "native-build-receipt.json"
    receipt = json.loads(path.read_text())
    require(receipt.get("profile") == "qualification-only" and
            receipt.get("scope") == "linux-objects-only" and
            receipt.get("build_pass") is True and
            receipt.get("linux_objects_pass") is True, "successful joined object build required")
    for key in ("deployment_authorized", "gpu_executed", "physical_retirement_certified",
                "same_boot_admitted", "kernel_linked", "kunit_executed", "rocr_build_pass",
                "deployed_source_equivalence"):
        require(receipt.get(key) is False, "unexpected prior authority: " + key)
    ls, kb = prior / "linux-source", prior / "linux-build"
    require(ls.resolve() == ls and kb.resolve() == kb, "symlinked source/build directory")
    staged = receipt["linux_stage"]
    require(staged.get("target") == "linux" and staged.get("profile") == "qualification-only" and
            staged.get("full_tree") is True and staged.get("source_context_pass") is True,
            "complete joined stage required")
    require(json.loads((ls / "gfx803-rfc-stage-receipt.json").read_text()) == staged,
            "staging receipt mismatch")
    require(staged["manifest_sha256"] == digest(MANIFEST), "manifest changed")
    series = json.loads(MANIFEST.read_text())["linux"]
    names = series["patches"] + series["qualification_patches"]
    require([p["name"] for p in staged["patches"]] == names, "patch order changed")
    for entry in staged["patches"]:
        require(digest(ROOT / "patches/linux" / entry["name"]) == entry["sha256"],
                "patch changed: " + entry["name"])
    objects = patched_c_objects(staged)
    require(receipt.get("patched_c_objects") == objects, "object coverage changed")
    before = receipt["artifacts"]
    require(set(before) == {"linux-build/" + o for o in objects}, "incomplete object receipt")
    require(before == receipt.get("object_phase_artifacts") == receipt.get("object_inventory_artifacts"),
            "inconsistent object identities")
    phases = receipt["phases"]
    require([p["phase"] for p in phases] == ["kernel-config", "kernel-prepare"] +
            ["obj-" + o.replace("/", "_") for o in objects], "incomplete build phases")
    for phase in phases:
        cmd = phase["command"]
        log = prior / phase["log"]
        require(phase.get("status") == "pass" and phase.get("returncode") == 0 and
                str(ls) in cmd and "O=" + str(kb) in cmd and
                log.resolve() == log and log.parent == prior and
                digest(log) == phase["log_sha256"], "phase evidence changed: " + phase["phase"])
    require(verify_staged_tree(ls, staged) == receipt.get("linux_full_tree_verified"),
            "full source identity changed")
    require(digest(kb / ".config") == receipt["effective_config_sha256"], "config changed")
    after = {rel: elf_artifact(prior / rel) for rel in before}
    require_object_continuity(before, after)
    return ls, kb, receipt


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prior", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--phase-timeout", type=int, default=90)
    a = p.parse_args()
    prior = a.prior.resolve(strict=True)
    root = a.out.resolve()
    require(a.jobs > 0 and a.phase_timeout > 0, "positive jobs and timeout required")
    require(root != prior and prior not in root.parents and root not in prior.parents and
            not root.exists(), "fresh independent attempt directory required")
    with (prior / ".joined-link.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        receipt_path = prior / "native-build-receipt.json"
        original = digest(receipt_path)
        ls, kb, receipt = validate(prior)
        require(digest(receipt_path) == original, "prior receipt changed")
        require(shutil.which("bc") is not None, "bc missing from PATH")
        root.mkdir(parents=True)
        state = dict(schema=1, profile="joined-linux-link-only", phases=[], prior=str(prior),
                     prior_receipt_sha256=original, effective_config_sha256=receipt["effective_config_sha256"],
                     build_pass=False, kernel_linked=False, modules_linked=False, kunit_executed=False,
                     gpu_executed=False, deployment_authorized=False, physical_retirement_certified=False,
                     same_boot_admitted=False, rocr_build_pass=False, deployed_source_equivalence=False,
                     scope="linked artifacts only; no boot or KUnit execution")
        checkpoint(root, state)
        try:
            effective = (kb / ".config").read_text().splitlines()
            make = ["make", "-C", ls, "O=" + str(kb), "-j" + str(a.jobs)]
            run_phase(root, state, "vmlinux", make + ["vmlinux"], a.phase_timeout)
            linked = {"linux-build/vmlinux": elf_artifact(kb / "vmlinux")}
            if "CONFIG_MODULES=y" in effective:
                run_phase(root, state, "kernel-modules", make + ["modules"], a.phase_timeout)
                if "CONFIG_DRM_AMDGPU=m" in effective:
                    rel = "drivers/gpu/drm/amd/amdgpu/amdgpu.ko"
                    linked["linux-build/" + rel] = elf_artifact(kb / rel)
                state["modules_linked"] = True
            validate(prior)
            require(digest(receipt_path) == original, "prior receipt changed during linkage")
            for rel, sha in linked.items():
                require(elf_artifact(prior / rel) == sha, "linked artifact changed: " + rel)
            state["artifacts"] = dict(receipt["artifacts"], **linked)
            state["kernel_linked"] = True
            state["build_pass"] = True
        except BaseException as exc:
            state["error"] = type(exc).__name__ + ": " + str(exc)
            raise
        finally:
            checkpoint(root, state)


if __name__ == "__main__":
    main()
