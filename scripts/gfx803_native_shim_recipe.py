#!/usr/bin/env python3
"""Stage Schaka's original SGEMM source/recipe, with path relocation only.

This is a CPU build helper. It never dispatches GPU work, activates a shim,
or treats the resulting ELF as a qualified release.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re

REVISION = "8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78"
OWNERS = {
    "scripts/build/sgemm-shim.sh": "49d80d3fefdf45a27dd62b93c500865767584bf5",
    "patches/rocblas/sgemm-shim/sgemm_shim.cpp": "321b2c50c8dc125e7a4a6bd636d918e690fcb387",
    "patches/rocblas/sgemm-shim/gfx803_gemm_lib.hip": "353d0e845cc2955ebc3d70abaed3ef997e7ea362",
    "patches/rocblas/sgemm-shim/gfx803_sgemm.h": "aba9c82750388eb8164cf0a3fdcb902ce713ed9c",
}
MARKERS = ("sb-takeover-no-algo-gate", "f16-takeover", "f16-map-nm")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def replace_exact(source, old, new, count):
    require(source.count(old) == count, "original recipe shape changed: " + old)
    return source.replace(old, new)


def relocate(source, native=False):
    source = replace_exact(source, "SHIM=/opt/rocm/lib/libgfx803_sgemm_shim.so",
                           'SHIM="$GFX803_SHIM_OUTPUT"', 1)
    if native:
        source = replace_exact(source, "-I/opt/rocm/include", '-I"$GFX803_NATIVE_BLAS/include" -I"$GFX803_NATIVE_RUNTIME/include" -I"$ROCM_PATH/include"', 1)
        source = replace_exact(source, "-L/opt/rocm/lib -Wl,-rpath,/opt/rocm/lib", '-L"$GFX803_NATIVE_BLAS/lib" -Wl,-rpath,"$GFX803_NATIVE_BLAS/lib"', 1)
    else:
        source = replace_exact(source, "/opt/rocm", "$ROCM_PATH", 3)
    source = replace_exact(source, "/patches/rocblas/sgemm-shim/",
                           "$GFX803_SHIM_SOURCE/", 2)
    source = replace_exact(source, "\nhipcc ", '\n"$GFX803_HIPCC" ', 1)
    require(all('grep -q "' + marker + '"' in source for marker in MARKERS),
            "missing original build-time marker check")
    require('--offload-arch=$ARCH' in source and '-O2 -fPIC -shared' in source,
            "original compile flags changed")
    require("/opt/rocm" not in source and "/patches/" not in source,
            "unrelocated input or output path")
    return source


def stage(source_map, out, native=False):
    source_map = json.loads(Path(source_map).read_text())
    require(set(source_map) == set(OWNERS), "exact original file inventory required")
    originals = {}
    for name, expected in OWNERS.items():
        raw = Path(source_map[name]).read_bytes()
        require(git_blob(raw) == expected, "original source blob changed: " + name)
        originals[name] = raw
    recipe = relocate(originals["scripts/build/sgemm-shim.sh"].decode("utf-8"), native=native)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    for name, raw in originals.items():
        (out / Path(name).name).write_bytes(raw)
    (out / "build.sh").write_text(recipe)
    (out / "source-owners.json").write_text(json.dumps(OWNERS, indent=2, sort_keys=True) + "\n")


def inside(path, root):
    return Path(path).resolve(strict=True).is_relative_to(root)


def unique_tool(root, relative_paths):
    root = Path(root).resolve(strict=True)
    paths = [root / p for p in relative_paths if (root / p).is_file()]
    require(paths, "selected SDK missing required compiler tool: " + str(relative_paths))
    require(all(inside(p, root) and os.access(p, os.X_OK) for p in paths),
            "compiler tool escapes selected SDK or is not executable")
    require(len({p.resolve(strict=True) for p in paths}) == 1,
            "ambiguous compiler tools inside selected SDK")
    return paths[0]


def linked_dependencies(text, rocm_root, expected_blas, native_runtime=None):
    root = Path(rocm_root).resolve(strict=True)
    found = set()
    blas = Path(expected_blas).resolve(strict=True)
    runtime = Path(native_runtime).resolve(strict=True) if native_runtime else root
    for line in text.splitlines():
        require("not found" not in line, "unresolved library: " + line)
        match = re.search(r"(?:=>\s*)?(/\S+)\s+\(0x[0-9a-fA-F]+\)", line)
        if not match:
            require(not line.strip() or line.strip().startswith("linux-vdso"),
                    "unrecognized loader line: " + line)
            continue
        p = Path(match[1]).resolve(strict=True)
        require(p.is_relative_to("/nix/store"), "non-Nix loader dependency: " + str(p))
        if p.name.startswith("librocblas"):
            require(p == blas, "wrong rocBLAS ELF: " + str(p))
        elif p.name.startswith(("libamdhip64", "libhsa-runtime64", "libhiprtc", "libhsakmt")):
            require(p.is_relative_to(runtime), "mixed ROCm runtime dependency: " + str(p))
        elif p.name.startswith("libamd_comgr"):
            require(p.is_relative_to(root), "mixed ROCm compiler dependency: " + str(p))
        found.add(p)
    require(Path(expected_blas).resolve(strict=True) in found,
            "new shim did not link selected rocBLAS")
    return sorted(map(str, found))


def audit(out, rocm_root, compiler, native_blas=None, native_runtime=None, native_compiler=False):
    out = Path(out)
    root = Path(rocm_root).resolve(strict=True)
    share = out / "share/gfx803"
    lib = out / "lib/libgfx803_sgemm_shim.so"
    compiler = Path(compiler).resolve(strict=True)
    require(compiler.is_relative_to(root), "compiler is outside selected SDK")
    require(json.loads((share / "source-owners.json").read_text()) == OWNERS,
            "source inventory changed")
    require(lib.is_file() and lib.stat().st_size > 0, "no compiled shim")
    require(bool(native_blas) == bool(native_runtime), "both native dependency owners required")
    expected_blas = (Path(native_blas) / "lib/librocblas.so" if native_blas else root / "core-10.1/lib/librocblas.so")
    deps = linked_dependencies((share / "ldd.txt").read_text(), root, expected_blas, native_runtime)
    doc = {
        "schema": "gfx803.native-sgemm-shim-candidate.v1",
        "source_repository": "Schaka/rocm-gfx803",
        "source_revision": REVISION,
        "source_owners": OWNERS,
        "rocm_store": str(root),
        "compiler": str(compiler),
        "compiler_sha256": sha(compiler),
        "library_sha256": sha(lib),
        "recipe_sha256": sha(share / "relocated-build.sh"),
        "build_log_sha256": sha(share / "build.log"),
        "dynamic_sha256": sha(share / "dynamic.txt"),
        "ldd_sha256": sha(share / "ldd.txt"),
        "linked_dependencies": deps,
        "bootstrap_imported_sdk": not native_compiler,
        "compiler_mode": "prospective-native-subset" if native_compiler else "imported-bootstrap",
        "native_blas": str(Path(native_blas).resolve(strict=True)) if native_blas else None,
        "native_runtime": str(Path(native_runtime).resolve(strict=True)) if native_runtime else None,
        "native_component_built": True,
        "gpu_executed": False,
        "release_admitted": False,
    }
    with (share / "receipt.json").open("x") as f:
        json.dump(doc, f, indent=2, sort_keys=True)
        f.write("\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sp = p.add_subparsers(dest="action", required=True)
    q = sp.add_parser("stage")
    q.add_argument("--source-map", required=True, type=Path)
    q.add_argument("--out", required=True, type=Path)
    q.add_argument("--native", action="store_true")
    q = sp.add_parser("tool")
    q.add_argument("--rocm-root", required=True, type=Path)
    q.add_argument("paths", nargs="+")
    q = sp.add_parser("audit")
    q.add_argument("--out", required=True, type=Path)
    q.add_argument("--rocm-root", required=True, type=Path)
    q.add_argument("--compiler", required=True, type=Path)
    q.add_argument("--native-blas", type=Path)
    q.add_argument("--native-runtime", type=Path)
    q.add_argument("--native-compiler", action="store_true")
    a = p.parse_args()
    if a.action == "stage":
        stage(a.source_map, a.out, native=a.native)
    elif a.action == "tool":
        print(unique_tool(a.rocm_root, a.paths))
    else:
        audit(a.out, a.rocm_root, a.compiler, a.native_blas, a.native_runtime, a.native_compiler)


if __name__ == "__main__":
    main()
