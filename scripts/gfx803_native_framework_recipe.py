#!/usr/bin/env python3
"""Source-owned framework recipes and candidate wheel inventory (no activation)."""
import argparse
from email.parser import BytesParser
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import zipfile

REVIEW = "31606972555846a3d5ba15fc4abcc1d01cb09ef7"
DONOR = "8fdcf7b1305d0cfc6fc8c1fc7b1bfb5f73494e78"
TORCH_REV = "d70fd61bab718a3d49b053efa8058efc0566b2b0"
RECIPES = {
    "pytorch": ("pytorch", "ce9dc5cedc2b9389ed9b68e8556bb03e812e1134"),
    "torchvision": ("torch-companion", "88531fd58c021d139dd8e8036c0a3abcdf6d95bf"),
    "torchaudio": ("torch-companion", "88531fd58c021d139dd8e8036c0a3abcdf6d95bf"),
    "ort": ("ort", "188fafb8661e4433bf257aa4b181d5caf6e84de6"),
    "vllm": ("vllm", "43c0b2507fff312a8ad4993b871beb50b36173af"),
}
DISTRIBUTIONS = {"pytorch": "torch", "torchvision": "torchvision",
                 "torchaudio": "torchaudio", "ort": "onnxruntime-migraphx",
                 "vllm": "vllm", "triton": "triton"}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def once(text, old, new):
    require(text.count(old) == 1, "changed original build boundary: " + old)
    return text.replace(old, new)


def relocate(component, text):
    if component == "pytorch":
        text = once(text, '. /scripts/lib/build-jobs.sh', '. "$GFX803_DONOR/scripts/lib/build-jobs.sh"')
        text = once(text, 'cd /pytorch', 'cd "$GFX803_SOURCE"')
        text = text.replace("/opt/rocm", "$GFX803_BUILD_PREFIX")
        # The private prefix has both LLVM aliases; the original absolute-path
        # wrapper must also cover the alternate path to the same compiler.
        text = once(text, 'chmod +x $GFX803_BUILD_PREFIX/lib/llvm/bin/clang++',
                    'chmod +x "$GFX803_BUILD_PREFIX/lib/llvm/bin/clang++"\n'
                    'if [ -e "$GFX803_BUILD_PREFIX/llvm/bin/clang++" ]; then\n'
                    '  rm -f "$GFX803_BUILD_PREFIX/llvm/bin/clang++"\n'
                    '  ln -s "$GFX803_BUILD_PREFIX/lib/llvm/bin/clang++" "$GFX803_BUILD_PREFIX/llvm/bin/clang++"\nfi')
        text = once(text, 'pip install --no-cache-dir dist/torch*.whl', ': # wheel only; downstream installs exact bytes')
        require('USE_ROCM=1 USE_CUDA=0' in text and 'python3 -m build --wheel --no-isolation' in text, "missing original torch build")
    elif component in ("torchvision", "torchaudio"):
        # The original companion script is already parameterized by source.
        require('python3 setup.py bdist_wheel' in text and 'FORCE_CUDA=0' in text, "changed companion flags")
    elif component == "ort":
        text = once(text, "SRC=/onnxruntime", 'SRC="$GFX803_SOURCE"')
        start = 'mkdir -p /eigen-src'
        end = 'echo "ONNX Runtime build: arch $ARCH"'
        require(text.count(start) == text.count(end) == 1, "changed Eigen acquisition boundary")
        text = text.split(start)[0] + 'test "$eigen_commit" = "$GFX803_EIGEN_REV"\ntest -d "$GFX803_EIGEN_SOURCE/Eigen"\n\n' + end + text.split(end)[1]
        text = once(text, '--skip_tests', '--skip_tests --skip_submodule_sync')
        text = once(text, '--use_migraphx --migraphx_home /opt/rocm', '--use_migraphx --migraphx_home "$GFX803_BUILD_PREFIX"')
        text = once(text, 'FETCHCONTENT_SOURCE_DIR_EIGEN=/eigen-src', 'FETCHCONTENT_SOURCE_DIR_EIGEN=$GFX803_EIGEN_SOURCE')
        text = once(text, '--cmake_extra_defines "onnxruntime_USE_COMPOSABLE_KERNEL=OFF"', '--cmake_extra_defines "onnxruntime_USE_COMPOSABLE_KERNEL=OFF" "FETCHCONTENT_TRY_FIND_PACKAGE_MODE=NEVER" "$@"')
        text += '\nmkdir -p "$GFX803_WHEELS"\ncp "$SRC"/dist/*.whl "$GFX803_WHEELS/"\n'
    elif component == "vllm":
        text = once(text, '. /scripts/lib/build-jobs.sh', '. "$GFX803_DONOR/scripts/lib/build-jobs.sh"')
        text = text.replace("/vllm-src", "$GFX803_SOURCE").replace("/opt/rocm", "$GFX803_BUILD_PREFIX")
        text = text.replace("/kernels", "$GFX803_KERNELS")
        require('VLLM_VERSION_OVERRIDE=0.29.0+gfx803' in text and text.count('--offload-arch=') == 3, "changed vLLM build")
    else:
        raise ValueError("unknown framework")
    text = text.replace("/wheels", "$GFX803_WHEELS")
    require("/opt/rocm" not in text and "/scripts/lib/build-jobs.sh" not in text.replace("$GFX803_DONOR/scripts/lib/build-jobs.sh", ""), "unrelocated path")
    return text


def stage(component, donor, out):
    stem, expected = RECIPES[component]
    path = "scripts/build/" + stem + ".sh"
    data = (donor / path).read_bytes()
    require(blob(data) == expected, "original recipe blob changed")
    owners = {path: expected}
    if component in ("pytorch", "vllm"):
        path = "scripts/lib/build-jobs.sh"
        owners[path] = blob((donor / path).read_bytes())
        require(owners[path] == "ff6e473779c6926522074ddd8262acbb2a4732d1", "build jobs blob changed")
    if component == "pytorch":
        for path, expected in (
            ("docker/pytorch.Dockerfile", "3ff9f6eb5a23a042c08b624cba1eaa3e356ca259"),
            ("patches/pytorch/apply-gfx803-topk-sort-fallback.sh", "c6bcbcfd8012377ab3ef391488d4d817d068c3fb"),
            ("patches/pytorch/gfx803-topk-sort-fallback.patch", "1b92f9a5edf1166a345ce8ef80b2f4ea8147de25"),
        ):
            require(blob((donor / path).read_bytes()) == expected, "review source changed: " + path)
            owners[path] = expected
    with (out / "build.sh").open("x") as stream:
        stream.write(relocate(component, data.decode()))
    with (out / "source-owners.json").open("x") as stream:
        json.dump(owners, stream, sort_keys=True, indent=2)
        stream.write("\n")


def wheel(component, directory):
    files = sorted(directory.glob("*.whl"))
    require(len(files) == 1, "exactly one wheel per framework: " + component)
    path = files[0]
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        require(len(set(names)) == len(names), "duplicate archive members")
        require(all(not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts for n in names), "unsafe archive member")
        meta = [n for n in names if n.endswith(".dist-info/METADATA")]
        tags = [n for n in names if n.endswith(".dist-info/WHEEL")]
        require(len(meta) == len(tags) == 1, "wheel metadata missing/ambiguous")
        m = BytesParser().parsebytes(z.read(meta[0]))
        tag = BytesParser().parsebytes(z.read(tags[0]))
        norm = lambda n: re.sub(r"[-_.]+", "-", n).lower()
        require(norm(m["Name"]) == DISTRIBUTIONS[component], "wrong distribution")
        def compatible(t):
            match = re.fullmatch(r"cp3(\d+)-(cp312[a-z]*|abi3)-([a-zA-Z0-9_.]+)", t)
            return bool(match and match[3].endswith("x86_64") and
                        ((int(match[1]) == 12) or (match[2] == "abi3" and 2 <= int(match[1]) <= 12)))
        require(any(compatible(t) for t in tag.get_all("Tag", [])), "wrong wheel ABI")
        row = {"distribution": norm(m["Name"]), "version": m["Version"], "sha256": digest(path), "wheel": str(path)}
        if component == "pytorch":
            require(m["Version"] == "2.14.0+gitd70fd61", "wrong reviewed torch version")
            with z.open("torch/lib/libtorch_hip.so") as f:
                require(f.read(4) == b"\x7fELF", "invalid torch HIP ELF")
            with z.open("torch/lib/libtorch_hip.so") as f:
                row["hip_member_sha256"] = hashlib.file_digest(f, "sha256").hexdigest()
        if component in ("ort", "vllm"):
            require(m["Version"].endswith("+gfx803"), "missing original gfx803 version marker")
    return row


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    s = sub.add_parser("stage")
    s.add_argument("--component", choices=RECIPES, required=True)
    s.add_argument("--donor", required=True, type=Path)
    s.add_argument("--out", required=True, type=Path)
    a = sub.add_parser("audit")
    a.add_argument("--component", choices=DISTRIBUTIONS, required=True)
    a.add_argument("--out", required=True, type=Path)
    a = p.parse_args()
    if a.action == "stage":
        stage(a.component, a.donor, a.out)
    else:
        row = wheel(a.component, a.out / "wheels")
        row.update(schema="gfx803.native-framework-candidate.v1", component=a.component,
                   gpu_executed=False, release_admitted=False)
        with (a.out / "share/gfx803/wheel-receipt.json").open("x") as f:
            json.dump(row, f, sort_keys=True, indent=2)
            f.write("\n")


if __name__ == "__main__":
    main()
