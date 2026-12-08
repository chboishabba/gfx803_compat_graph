#!/usr/bin/env python3
"""Stage the ordered native RFC series on a disposable copy; never open GPU.

No build, installed-driver changes, checkout changes, or physical acceptance.
The source must already contain the stated donor prerequisites. On a mismatch
stop at the first patch and preserve the original source untouched.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "patches/gfx803-native-rfc-series.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage(target, source, destination, *, full_tree=False, qualification=False, drm_retirement=False):
    series = json.loads(MANIFEST.read_text())[target]
    if drm_retirement:
        if target != "linux" or qualification:
            raise ValueError("separate Linux DRM qualification profile only")
        names = list(series["drm_qualification_patches"])
        if not names:
            raise ValueError("empty DRM qualification profile")
    else:
        names = list(series["patches"])
        if qualification:
            names += series["qualification_patches"]
    if len(names) != len(set(names)):
        raise ValueError("duplicate ordered patch")
    patches = [ROOT / "patches" / target / name for name in names]
    touched = set()
    for patch in patches:
        for line in patch.read_text().splitlines():
            if line.startswith("--- a/") or line.startswith("+++ b/"):
                rel = Path(line[6:])
                if rel.is_absolute() or ".." in rel.parts:
                    raise ValueError("invalid patch path")
                touched.add(rel)
    source = source.resolve(strict=True)
    destination = destination.resolve()
    if destination == source or source in destination.parents:
        raise ValueError("destination must be outside input tree")
    if destination.exists():
        raise ValueError("refuse to overwrite destination")
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Stage on the destination filesystem, without mutating the input checkout.
    # A full tree retains build inputs; .git is never copied or modified.
    with tempfile.TemporaryDirectory(prefix=".gfx803-rfc-", dir=destination.parent) as tmp:
        work = Path(tmp) / "tree"
        if full_tree:
            shutil.copytree(source, work, symlinks=True,
                            ignore=lambda folder, names: {".git"} if ".git" in names else set())
        else:
            work.mkdir()
        inputs = {}
        for rel in sorted(touched):
            src = (source / rel).resolve(strict=True)
            if src != source / rel or not src.is_file():
                raise ValueError("source path outside tree: " + str(rel))
            dst = work / rel
            if not full_tree:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
            inputs[str(rel)] = digest(dst)
            if inputs[str(rel)] != digest(src):
                raise ValueError("input changed during staging: " + str(rel))
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        # Do not let git discover an enclosing checkout.
        env["GIT_CEILING_DIRECTORIES"] = str(work.parent)
        applied = []
        for patch in patches:
            for flags in (["--check"], []):
                subprocess.run(["git", "apply", *flags, str(patch.resolve())],
                               cwd=work, env=env, check=True, timeout=90)
            applied.append({"name": patch.name, "sha256": digest(patch)})
        outputs = {str(rel): digest(work / rel) for rel in sorted(touched)}
        receipt = {"schema": 1, "target": target, "reference": series["reference"],
                   "input_source": str(source), "patches": applied,
                   "full_tree": full_tree, "manifest_sha256": digest(MANIFEST),
                   "profile": ("drm-retirement-only" if drm_retirement else
                               "qualification-only" if qualification else "active-rfc"),
                   "deployment_authorized": False,
                   "deployed_source_equivalence": False,
                   "input_sha256": inputs, "output_sha256": outputs,
                   "source_context_pass": True, "build_pass": False,
                   "gpu_executed": False, "physical_retirement_certified": False}
        (work / "gfx803-rfc-stage-receipt.json").write_text(
            json.dumps(receipt, indent=2, sort_keys=True) + "\n")
        if destination.exists():
            raise ValueError("refuse to overwrite destination")
        # Publish only after every patch and receipt succeeds. No second full copy.
        work.rename(destination)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, choices=("linux", "rocr"))
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--full-tree", action="store_true",
                        help="copy the complete source tree for an offline build")
    parser.add_argument("--qualification-only", action="store_true",
                        help="include unqualified candidates; build only, never deploy")
    parser.add_argument("--drm-retirement-only", action="store_true",
                        help="stage only the separate DRM source candidates, never deploy")
    args = parser.parse_args()
    result = stage(args.target, args.source, args.out, full_tree=args.full_tree,
                   qualification=args.qualification_only,
                   drm_retirement=args.drm_retirement_only)
    print(json.dumps({"staged": len(result["patches"]), "out": str(args.out),
                      "gpu_executed": False, "build_pass": False}))


if __name__ == "__main__":
    main()
