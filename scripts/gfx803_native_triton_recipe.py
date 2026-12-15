#!/usr/bin/env python3
"""Split Schaka's Triton recipe at its actual compiler and wheel boundaries."""
import argparse
import hashlib
import json
from pathlib import Path
import re

RECIPE = "scripts/build/triton.sh"
BLOB = "17c064aa866a43b7c122504ae1a71b81d9dfd273"
JOBS_BLOB = "ff6e473779c6926522074ddd8262acbb2a4732d1"
DRIVERS = ("gfx803-isa-family", "gfx803-dpp-broadcast-warpreduce",
           "fold-true-cmpi-while-nested-in-for-hang", "gfx803-vdot-gate")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def split_recipe(text):
    start = "cmake -S /llvm-project/llvm -B /llvm-build -G Ninja"
    end = 'echo "triton build: $jobs parallel jobs"'
    p_start = "bash /patches/triton/apply-gfx803-isa-family.sh /triton-src"
    p_end = 'llvm_hash="$(python3 -c '
    require(all(text.count(s) == 1 for s in (start, end, p_start, p_end)), "changed donor recipe boundary")
    patches = text.split(p_start)[1].split(p_end)[0]
    patches = p_start + patches
    require(tuple(re.findall(r"^bash /patches/triton/apply-(.+)\.sh /triton-src$", patches, re.M)) == DRIVERS,
            "changed patch driver order")
    patches = patches.replace("/patches/triton/", "$GFX803_DONOR/patches/triton/").replace("/triton-src", "$GFX803_TRITON_SOURCE")
    head = '#!/bin/sh\nset -eu\n. "$GFX803_DONOR/scripts/lib/build-jobs.sh"\njobs="$(resolve_build_jobs)"\n'
    llvm = start + text.split(start)[1].split(end)[0]
    llvm = llvm.replace("rm -rf /llvm-build /llvm-project", "rm -rf /llvm-build")
    llvm = llvm.replace("/llvm-project", "$GFX803_LLVM_SOURCE").replace("/llvm-build", "$TMPDIR/llvm-build").replace("/opt/triton-llvm", "$GFX803_LLVM_OUTPUT")
    wheel = end + text.split(end)[1]
    wheel = wheel.replace("rm -rf /opt/triton-llvm", ": # immutable LLVM input")
    wheel = wheel.replace("/opt/triton-llvm", "$GFX803_LLVM_OUTPUT").replace("/triton-src", "$GFX803_TRITON_SOURCE").replace("/wheels", "$GFX803_WHEEL_OUTPUT").replace("/tmp/", "$TMPDIR/")
    require("LLVM_ENABLE_RTTI=ON" in llvm and "LLVM_ABI_BREAKING_CHECKS=FORCE_OFF" in llvm
            and "install-distribution" in llvm and "FileCheck" in llvm and "GCN3" in wheel,
            "missing original compiler or wheel acceptance checks")
    return {"patch.sh": "#!/bin/sh\nset -eu\n" + patches, "llvm.sh": head + llvm, "wheel.sh": head + wheel}


def check_pin(triton, repository, revision):
    info = json.loads((triton / "cmake/llvm-info.json").read_text())
    require(re.fullmatch(r"[0-9a-f]{40}", revision) is not None and
            re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) is not None,
            "invalid immutable LLVM pin")
    require(info["llvm_hash"] == revision and info.get("repository", "triton-lang/llvm-project") == repository,
            "LLVM source is not the Triton compiler pin")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--donor", type=Path, required=True)
    p.add_argument("--triton", type=Path, required=True)
    p.add_argument("--llvm-repo", required=True)
    p.add_argument("--llvm-rev", required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    data = (a.donor / RECIPE).read_bytes()
    require(blob(data) == BLOB and blob((a.donor / "scripts/lib/build-jobs.sh").read_bytes()) == JOBS_BLOB,
            "changed Schaka source blob")
    check_pin(a.triton, a.llvm_repo, a.llvm_rev)
    owners = {RECIPE: BLOB, "scripts/lib/build-jobs.sh": JOBS_BLOB}
    for driver in DRIVERS:
        for name in ("apply-" + driver + ".sh", driver + ".patch"):
            path = "patches/triton/" + name
            owners[path] = blob((a.donor / path).read_bytes())
    for name, body in split_recipe(data.decode()).items():
        with (a.out / name).open("x") as f:
            f.write(body)
    with (a.out / "source-owners.json").open("x") as f:
        json.dump(owners, f, sort_keys=True, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
