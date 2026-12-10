#!/usr/bin/env python3
"""Continue a successful DRM object build to linked artifacts, never boot/install.

Reuse only the disposable source/build pair in the prior qualification output.
Each invocation has fresh logs and a bounded make phase; interrupted builds
can be continued with a new attempt directory. No physical acceptance.
"""
import argparse
import fcntl
import json
from pathlib import Path
import shutil

from gfx803_native_rfc_stage import ROOT, MANIFEST, digest, verify_staged_tree
from gfx803_native_qualification_build import checkpoint, run_phase
from gfx803_drm_qualification_build import OBJECTS, validate_object_coverage


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(prior):
    receipt = json.loads((prior / "native-build-receipt.json").read_text())
    require(receipt.get("profile") == "drm-retirement-only" and
            receipt.get("build_pass") is True, "successful isolated object build required")
    for key in ("deployment_authorized", "gpu_executed",
                "physical_retirement_certified", "same_boot_admitted",
                "kernel_linked", "kunit_executed"):
        require(receipt.get(key) is False, "unexpected prior authority: " + key)
    require(set(receipt.get("artifacts", {})) == set(OBJECTS), "incomplete object receipt")
    ls, kb = prior / "linux-source", prior / "linux-build"
    require(ls.resolve() == ls and kb.resolve() == kb, "symlinked build/source directory")
    staged = receipt["linux_stage"]
    require(receipt.get("patched_c_objects") == validate_object_coverage(staged),
            "missing or inconsistent patched C coverage receipt")
    require(staged.get("full_tree") is True and staged.get("source_context_pass") is True,
            "complete staged tree required")
    require(json.loads((ls / "gfx803-rfc-stage-receipt.json").read_text()) == staged,
            "staging receipt mismatch")
    require(staged["manifest_sha256"] == digest(MANIFEST), "manifest changed")
    names = json.loads(MANIFEST.read_text())["linux"]["drm_qualification_patches"]
    require([p["name"] for p in staged["patches"]] == names, "patch order changed")
    for entry in staged["patches"]:
        require(digest(ROOT / "patches/linux" / entry["name"]) == entry["sha256"],
                "patch changed: " + entry["name"])
    for rel, sha in staged["output_sha256"].items():
        path = ls / rel
        require(path.resolve() == path and ls in path.parents and digest(path) == sha,
                "staged source changed: " + rel)
    require(verify_staged_tree(ls, staged) == receipt.get("linux_full_tree_verified"),
            "complete staged tree was not verified by the prior build")
    require(digest(kb / ".config") == receipt["effective_config_sha256"], "effective config changed")
    for rel, sha in receipt["artifacts"].items():
        path = kb / rel
        require(path.resolve() == path and digest(path) == sha, "prior object changed: " + rel)
    return ls, kb, receipt


def elf_artifact(path):
    require(path.is_file() and path.resolve() == path, "missing linked artifact: " + str(path))
    with path.open("rb") as stream:
        require(stream.read(4) == b"\x7fELF", "not an ELF artifact: " + str(path))
    return digest(path)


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
    require(root != prior and prior not in root.parents and root not in prior.parents
            and not root.exists(), "fresh independent attempt directory required")
    # Serialize invocations of this continuation tool, not unrelated make users.
    with (prior / ".drm-link.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        ls, kb, receipt = validate(prior)
        require(shutil.which("bc") is not None, "bc missing from PATH")
        root.mkdir(parents=True)
        state = dict(schema=1, profile="drm-retirement-link-only", phases=[],
                     prior_receipt_sha256=digest(prior / "native-build-receipt.json"),
                     effective_config_sha256=receipt["effective_config_sha256"],
                     prior=str(prior), build_pass=False, kernel_linked=False,
                     modules_linked=False, kunit_executed=False, gpu_executed=False,
                     deployment_authorized=False, physical_retirement_certified=False,
                     same_boot_admitted=False, bc=shutil.which("bc"),
                     scope="linked artifacts only; no boot or KUnit execution")
        checkpoint(root, state)
        try:
            effective = (kb / ".config").read_text().splitlines()
            make = ["make", "-C", ls, "O=" + str(kb), "-j" + str(a.jobs)]
            run_phase(root, state, "vmlinux", make + ["vmlinux"], a.phase_timeout)
            state["artifacts"] = {"vmlinux": elf_artifact(kb / "vmlinux")}
            state["kernel_linked"] = True
            checkpoint(root, state)
            if "CONFIG_MODULES=y" in effective:
                run_phase(root, state, "kernel-modules", make + ["modules"], a.phase_timeout)
                for option, rel in (
                    ("CONFIG_DRM_AMDGPU=m", "drivers/gpu/drm/amd/amdgpu/amdgpu.ko"),
                    ("CONFIG_DMABUF_KUNIT_TEST=m", "drivers/dma-buf/dmabuf_kunit.ko"),
                ):
                    if option in effective:
                        state["artifacts"][rel] = elf_artifact(kb / rel)
                state["modules_linked"] = True
            require(digest(kb / ".config") == state["effective_config_sha256"],
                    "config changed during linkage")
            # Make may silently rebuild a prior object. Do not promote a link
            # receipt if the original source/config/object identity changed.
            validate(prior)
            require(digest(prior / "native-build-receipt.json") == state["prior_receipt_sha256"],
                    "prior receipt changed during linkage")
            state["build_pass"] = True
        except BaseException as exc:
            state["error"] = type(exc).__name__ + ": " + str(exc)
            raise
        finally:
            checkpoint(root, state)


if __name__ == "__main__":
    main()
