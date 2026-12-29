#!/usr/bin/env python3
"""Relocate Schaka's exact ROCr/CLR recipe; audit a separate bootstrap output."""
import argparse
import hashlib
import json
from pathlib import Path
import re

REV = "8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78"
RECIPE = "scripts/build/rocr-clr.sh"
JOBS = "scripts/lib/build-jobs.sh"
OWNERS = {
    RECIPE: "2b8f5952a6c63993ab7e89afaa36e2f18dcbd7be",
    JOBS: "ff6e473779c6926522074ddd8262acbb2a4732d1",
}
ORDER = (
    "hsa-agent-rejects-legacy-doorbell",
    "opencl-gfx8-hardcoded-rejection",
    "sdma-doorbell-missing-sfence",
    "va-reuse-defer",
    "va-reuse-defer-mapping",
    "va-reuse-defer-noremap",
    "pinned-release-system-scope",
    "graph-replay-batch-chunk-deadlock",
    "d2h-staged-copy",
    "d2h-null-dsthost",
    "aql-ring-queue-full-workaround",
    "gfx803-tc-invalidate-acquire-mem",
)
RUNTIME = ("libhsa-runtime64", "libamdhip64", "libhiprtc", "libhiprtc-builtins")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def once(text, old, new):
    require(text.count(old) == 1, "changed original recipe shape: " + old)
    return text.replace(old, new)


def relocate(recipe):
    marker = 'jobs="$(resolve_build_jobs)"'
    require(recipe.count(marker) == 1, "missing original build boundary")
    patch, build = recipe.split(marker)
    order = re.search(r"for p in \\\n(.*?)\ndo\n", patch, re.S)
    require(order is not None and tuple(order[1].replace("\\", "").split()) == ORDER,
            "original patch order changed")
    patch = once(patch, "SRC=/rocm-systems-src", 'SRC="$GFX803_SYSTEMS_SOURCE"')
    patch = once(patch, ". /scripts/lib/build-jobs.sh", '. "$GFX803_DONOR/scripts/lib/build-jobs.sh"')
    patch = once(patch, 'sh "/patches/rocm-systems/', 'sh "$GFX803_DONOR/patches/rocm-systems/')
    build = '#!/bin/sh\nset -eu\nSRC="$GFX803_SYSTEMS_SOURCE"\n. "$GFX803_DONOR/scripts/lib/build-jobs.sh"\n' + marker + build
    build = once(build, "-DCMAKE_PREFIX_PATH=/opt/rocm",
                 '"-DCMAKE_PREFIX_PATH=$GFX803_NATIVE_PREFIX;$GFX803_BOOTSTRAP_PREFIX"')
    # The new output starts empty. The imported SDK supplies build tools,
    # not stock ROCr/CLR files to be mistaken for the new installation.
    build = build.replace("/opt/rocm", "$GFX803_NATIVE_PREFIX")
    build = build.replace("/tmp/", "$TMPDIR/")
    require("/opt/rocm" not in build and "/rocm-systems-src" not in patch,
            "unrelocated path")
    return patch, build


def stage(donor, out):
    inventory = {}
    for path, expected in OWNERS.items():
        data = (donor / path).read_bytes()
        require(blob(data) == expected, "unexpected original source blob: " + path)
        inventory[path] = expected
    # The fixed-output fetch pins the entire original Schaka tree. Record
    # every actual driver and patch blob, including its original attribution.
    for name in ORDER:
        for ext in (".sh", ".patch"):
            path = "patches/rocm-systems/" + name + ext
            inventory[path] = blob((donor / path).read_bytes())
    patch, build = relocate((donor / RECIPE).read_text())
    for name, value in (("patch.sh", patch), ("build.sh", build),
                        ("source-owners.json", json.dumps(inventory, sort_keys=True, indent=2) + "\n")):
        with (out / name).open("x") as stream:
            stream.write(value)


def audit(out, sdk, native_compiler=False):
    out, sdk = out.resolve(strict=True), sdk.resolve(strict=True)
    share = out / "share/gfx803"
    libraries = {}
    for name in RUNTIME:
        file = (out / "lib" / (name + ".so")).resolve(strict=True)
        require(file.is_relative_to(out / "lib"), "runtime escaped new output")
        with file.open("rb") as stream:
            require(stream.read(4) == b"\x7fELF", "missing runtime ELF")
        deps = []
        for line in (share / (name + ".ldd.txt")).read_text().splitlines():
            require("not found" not in line, "unresolved library: " + line)
            match = re.search(r"(?:=>\s*)?(/\S+)\s+\(0x[0-9a-fA-F]+\)", line)
            if not match:
                require(not line.strip() or line.strip().startswith("linux-vdso"),
                        "unknown loader line: " + line)
                continue
            dep = Path(match[1]).resolve(strict=True)
            require(dep.is_relative_to("/nix/store"), "non-Nix library: " + str(dep))
            if dep.name.startswith(RUNTIME + ("libhsakmt",)):
                require(dep.is_relative_to(out), "imported runtime leaked into native build: " + str(dep))
            if dep.name.startswith(("libamd_comgr", "libamd_comgr64")):
                require(dep.is_relative_to(sdk) or dep.is_relative_to(out), "mixed compiler SDK")
            deps.append(str(dep))
        libraries[name] = {"sha256": sha(file), "file": str(file), "linked_dependencies": deps}
    rev = (share / "rocm-systems-revision").read_text().strip()
    require(re.fullmatch(r"[0-9a-f]{40}", rev) is not None, "invalid ROCm source revision")
    receipt = {
        "schema": "gfx803.native-rocr-clr-candidate.v1",
        "source_repository": "Schaka/rocm-gfx803", "source_revision": REV,
        "rocm_systems_revision": rev, "bootstrap_sdk": str(sdk),
        "source_owners": json.loads((share / "source-owners.json").read_text()),
        "patch_order": list(ORDER), "libraries": libraries,
        "build_recipe_sha256": sha(share / "build.sh"),
        "build_log_sha256": sha(share / "build.log"),
        "patch_log_sha256": sha(share / "patch.log"),
        "native_component_built": True, "native_sdk_built": False,
        "compiler_mode": "prospective-native-subset" if native_compiler else "imported-bootstrap",
        "gpu_executed": False, "release_admitted": False,
    }
    with (share / "receipt.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    s = sub.add_parser("stage")
    s.add_argument("--donor", required=True, type=Path)
    s.add_argument("--out", required=True, type=Path)
    a = sub.add_parser("audit")
    a.add_argument("--out", required=True, type=Path)
    a.add_argument("--sdk", required=True, type=Path)
    a.add_argument("--native-compiler", action="store_true")
    args = parser.parse_args()
    if args.action == "stage":
        stage(args.donor, args.out)
    else:
        audit(args.out, args.sdk, args.native_compiler)


if __name__ == "__main__":
    main()
