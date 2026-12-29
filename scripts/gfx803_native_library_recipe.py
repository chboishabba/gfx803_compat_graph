#!/usr/bin/env python3
"""Relocate the original Schaka library recipes into fresh candidate outputs."""
import argparse
import hashlib
import json
from pathlib import Path
import re

REV = "8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78"
RECIPES = {
    "rocblas": ("1a9b2cff63a6e1b15a412fdbb0f193213a4a714b", "/rocblas-src-root", "librocblas"),
    "miopen": ("6f66013bf5199ffda6f3c127c2a8dbbac6d3b37d", "/miopen-src-root", "libMIOpen"),
    "rocsolver": ("1288ac0fa9ee6d0f4e31149a110c474cc02fdc37", "/solver-src-root", "librocsolver"),
    "migraphx": ("40166f5bea08fc94951e4eb664f9c8fa0f37714f", "/migraphx-src", None),
}
JOBS = "ff6e473779c6926522074ddd8262acbb2a4732d1"
DRIVERS = {
    "rocblas": ("wgm-miscompute-source", "small-gemm-assembly-miscompute", "tensile-gfx803-fp16-nond16"),
    "miopen": ("winograd-fused-conv-miscompute", "reduce-prod-wrong-identity"),
    "rocsolver": ("rocsolver-wavesize-gfx8",),
    "migraphx": ("gfx-default-rocblas-hipblaslt-off-build-failure",),
}
FAMILIES = ("libhsa-runtime64", "libamdhip64", "libhiprtc", "libhsakmt", "librocblas", "libMIOpen", "librocsolver", "libamd_comgr", "librocrand")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def once(text, old, new):
    require(text.count(old) == 1, "changed original recipe boundary: " + old)
    return text.replace(old, new)


def relocate(component, recipe):
    _, root, library = RECIPES[component]
    marker = 'jobs="$(resolve_build_jobs)"'
    require(recipe.count(marker) == 1, "missing original build boundary")
    patch, build = recipe.split(marker)
    found = re.findall(r"^sh /patches/" + component + r"/([^/\s]+)\.sh ", patch, re.M)
    require(tuple(found) == DRIVERS[component], "original patch order changed")
    patch = patch.replace(root, "$GFX803_SOURCE_ROOT")
    patch = once(patch, ". /scripts/lib/build-jobs.sh", '. "$GFX803_DONOR/scripts/lib/build-jobs.sh"')
    patch = patch.replace("/patches/" + component + "/", "$GFX803_DONOR/patches/" + component + "/")
    if component == "migraphx":
        # rbuild/cget has additional unpinned network inputs. Stage the exact
        # patched source now, but do not advertise a hermetic build yet.
        return patch, None
    src = "$GFX803_SOURCE_ROOT/projects/" + component
    setup = '#!/bin/sh\nset -eu\nROOT="$GFX803_SOURCE_ROOT"\nSRC="' + src + '"\nARCH=gfx803\n. "$GFX803_DONOR/scripts/lib/build-jobs.sh"\n'
    build = setup + marker + build
    if component == "rocblas":
        # Original install tree and all original checks, but no preexisting
        # stock library in the installation prefix.
        build = build.replace("/opt/rocm", "$GFX803_NATIVE_PREFIX").replace("/tmp/", "$TMPDIR/")
    elif component == "miopen":
        build = once(build, "CXX=/opt/rocm/bin/amdclang++", 'CXX="$GFX803_SDK_PREFIX/bin/amdclang++"')
        build = once(build, "-DCMAKE_PREFIX_PATH=/miopen-deps", '"-DCMAKE_PREFIX_PATH=$GFX803_CMAKE_PREFIXES"')
        boundary = "cp -a lib/libMIOpen.so* /tmp/"
        require(build.count(boundary) == 1, "changed MIOpen output boundary")
        # Native consumers require the matching headers and CMake exports.
        # The original Docker copy relied on those already in its base image.
        build = once(build, '-DCMAKE_BUILD_TYPE=Release',
                     '-DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$GFX803_NATIVE_PREFIX" -DCMAKE_INSTALL_LIBDIR=lib -DMIOPEN_INSTALL_GPU_DATABASES=gfx803 -DFETCHCONTENT_FULLY_DISCONNECTED=ON')
        build = build.split(boundary)[0] + 'cmake --install .\n'
    elif component == "rocsolver":
        build = once(build, "-DROCM_PATH=/opt/rocm -DCMAKE_PREFIX_PATH=/opt/rocm", '"-DROCM_PATH=$GFX803_SDK_PREFIX" "-DCMAKE_PREFIX_PATH=$GFX803_CMAKE_PREFIXES"')
        build = once(build, "-DCMAKE_CXX_COMPILER=/opt/rocm/bin/hipcc", '"-DCMAKE_CXX_COMPILER=$GFX803_SDK_PREFIX/bin/hipcc"')
        build = build.replace("/rs-build", "$TMPDIR/rs-build")
        boundary = "cp -a $TMPDIR/rs-build/library/src/librocsolver.so* /tmp/"
        require(build.count(boundary) == 1, "changed rocSOLVER output boundary")
        build = once(build, '-DCMAKE_BUILD_TYPE=Release',
                     '-DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$GFX803_NATIVE_PREFIX" -DCMAKE_INSTALL_LIBDIR=lib')
        build = build.split(boundary)[0] + 'cmake --install "$TMPDIR/rs-build"\n'
    require("/opt/rocm" not in build and "/miopen-deps" not in build, "unrelocated path")
    return patch, build


def stage(component, donor, out):
    recipe = "scripts/build/" + component + ".sh"
    jobs = "scripts/lib/build-jobs.sh"
    owners = {recipe: RECIPES[component][0], jobs: JOBS}
    for path, expected in owners.items():
        require(blob((donor / path).read_bytes()) == expected, "original blob changed: " + path)
    for name in DRIVERS[component]:
        for ext in (".sh", ".patch"):
            path = "patches/" + component + "/" + name + ext
            owners[path] = blob((donor / path).read_bytes())
    if component == "rocblas":
        path = "patches/rocblas/r9nano_Cijk_Ailk_Bljk_HB.yaml"
        owners[path] = blob((donor / path).read_bytes())
    patch, build = relocate(component, (donor / recipe).read_text())
    outputs = {"patch.sh": patch, "source-owners.json": json.dumps(owners, sort_keys=True, indent=2) + "\n"}
    if build is not None:
        outputs["build.sh"] = build
    for name, value in outputs.items():
        with (out / name).open("x") as stream:
            stream.write(value)


def audit(component, out, dependencies, native_compiler=False):
    out = out.resolve(strict=True)
    share = out / "share/gfx803"
    family = RECIPES[component][2]
    require(family is not None, "no compiled MIGraphX recipe")
    root = out / "lib"
    files = sorted(root.glob(family + ".so*"))
    real = {p.resolve(strict=True) for p in files}
    require(len(real) == 1, "ambiguous or missing output ELF family")
    lib = real.pop()
    require(lib.is_relative_to(root) and (root / (family + ".so")).resolve(strict=True) == lib,
            "output library symlink escapes or misses family")
    with lib.open("rb") as stream:
        require(stream.read(4) == b"\x7fELF", "missing output ELF")
    if component in ("miopen", "rocsolver"):
        config_names = ("miopen-config.cmake", "miopenconfig.cmake") if component == "miopen" else ("rocsolver-config.cmake", "rocsolverconfig.cmake")
        require(any(p.name.lower() in config_names for p in out.rglob("*.cmake")),
                "missing native CMake package export")
        header = "miopen/miopen.h" if component == "miopen" else "rocsolver/rocsolver.h"
        require((out / "include" / header).is_file(), "missing native public header")
    if component == "miopen":
        require(lib.stat().st_size >= 10_000_000, "MIOpen original minimum size failed")
    if component in ("rocblas", "rocsolver"):
        minimum = 1_000_000 if component == "rocblas" else 100_000
        require((share / "fatbin.bin").stat().st_size >= minimum, "original fatbin size gate failed")
    owners = {family: out}
    # An imported bootstrap may still supply the unmodified rocRAND donor.
    if component == "miopen" and not native_compiler and "librocrand" not in dependencies:
        dependencies = dict(dependencies, librocrand=dependencies["libamd_comgr"])
    for name, path in dependencies.items():
        require(name in FAMILIES and name not in owners, "ambiguous dependency family")
        owners[name] = Path(path).resolve(strict=True)
    linked = []
    for line in (share / "ldd.txt").read_text().splitlines():
        require("not found" not in line, "unresolved library: " + line)
        match = re.search(r"(?:=>\s*)?(/\S+)\s+\(0x[0-9a-fA-F]+\)", line)
        if not match:
            require(not line.strip() or line.strip().startswith("linux-vdso"), "unknown loader line")
            continue
        dep = Path(match[1]).resolve(strict=True)
        require(dep.is_relative_to("/nix/store"), "non-Nix loader dependency: " + str(dep))
        for name in sorted(FAMILIES, key=len, reverse=True):
            if dep.name == name + ".so" or dep.name.startswith(name + ".so.") or dep.name.startswith(name + "-"):
                require(name in owners and dep.is_relative_to(owners[name]), "unselected ROCm dependency: " + str(dep))
                break
        linked.append(str(dep))
    if component == "rocsolver":
        require(any(Path(p).name.startswith("librocblas.so") for p in linked), "rocSOLVER did not load selected rocBLAS")
    revision = (share / "upstream-revision").read_text().strip()
    require(re.fullmatch(r"[0-9a-f]{40}", revision) is not None, "invalid upstream source revision")
    receipt = {"schema": "gfx803.native-library-candidate.v1", "component": component,
               "upstream_repository": "ROCm/rocm-libraries", "upstream_revision": revision,
               "source_repository": "Schaka/rocm-gfx803", "source_revision": REV,
               "library_sha256": digest(lib), "library": str(lib), "linked_dependencies": linked,
               "dependency_owners": {k: str(v) for k, v in owners.items()},
               "source_owners": json.loads((share / "source-owners.json").read_text()),
               "build_recipe_sha256": digest(share / "build.sh"), "build_log_sha256": digest(share / "build.log"),
               "patch_log_sha256": digest(share / "patch.log"),
               "dynamic_sha256": digest(share / "dynamic.txt"), "ldd_sha256": digest(share / "ldd.txt"),
               "compiler_mode": "prospective-native-subset" if native_compiler else "imported-bootstrap",
               "native_component_built": True, "native_sdk_built": False, "gpu_executed": False, "release_admitted": False}
    with (share / "receipt.json").open("x") as stream:
        json.dump(receipt, stream, sort_keys=True, indent=2)
        stream.write("\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    for name in ("stage", "audit"):
        q = sub.add_parser(name)
        q.add_argument("--component", choices=RECIPES, required=True)
        q.add_argument("--out", type=Path, required=True)
        if name == "stage":
            q.add_argument("--donor", type=Path, required=True)
        else:
            q.add_argument("--dependencies", type=Path, required=True)
            q.add_argument("--native-compiler", action="store_true")
    a = p.parse_args()
    if a.action == "stage":
        stage(a.component, a.donor, a.out)
    else:
        audit(a.component, a.out, json.loads(a.dependencies.read_text()), a.native_compiler)


if __name__ == "__main__":
    main()
