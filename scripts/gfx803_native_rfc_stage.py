#!/usr/bin/env python3
"""Stage the ordered native RFC series on a disposable copy; never open GPU.

No build, installed-driver changes, checkout changes, or physical acceptance.
The source must already contain the stated donor prerequisites. On a mismatch
stop at the first patch and preserve the original source untouched.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "patches/gfx803-native-rfc-series.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage(target, source, destination):
    series = json.loads(MANIFEST.read_text())[target]
    patches = [ROOT / "patches" / target / name for name in series["patches"]]
    touched = set()
    for patch in patches:
        for line in patch.read_text().splitlines():
            if line.startswith("--- a/") or line.startswith("+++ b/"):
                rel = Path(line[6:])
                if rel.is_absolute() or ".." in rel.parts:
                    raise ValueError("invalid patch path")
                touched.add(rel)
    source = source.resolve(strict=True)
    if destination.exists():
        raise ValueError("refuse to overwrite destination")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="gfx803-rfc-") as tmp:
        work = Path(tmp)
        inputs = {}
        for rel in sorted(touched):
            src = (source / rel).resolve(strict=True)
            if source not in src.parents or not src.is_file():
                raise ValueError("source path outside tree: " + str(rel))
            dst = work / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            inputs[str(rel)] = digest(dst)
        applied = []
        for patch in patches:
            for flags in (["--check"], []):
                subprocess.run(["git", "apply", *flags, str(patch.resolve())],
                               cwd=work, check=True, timeout=90)
            applied.append({"name": patch.name, "sha256": digest(patch)})
        outputs = {str(rel): digest(work / rel) for rel in sorted(touched)}
        receipt = {"schema": 1, "target": target, "reference": series["reference"],
                   "input_source": str(source), "patches": applied,
                   "input_sha256": inputs, "output_sha256": outputs,
                   "source_context_pass": True, "build_pass": False,
                   "gpu_executed": False, "physical_retirement_certified": False}
        (work / "gfx803-rfc-stage-receipt.json").write_text(
            json.dumps(receipt, indent=2, sort_keys=True) + "\n")
        shutil.copytree(work, destination)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, choices=("linux", "rocr"))
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    result = stage(args.target, args.source, args.out)
    print(json.dumps({"staged": len(result["patches"]), "out": str(args.out),
                      "gpu_executed": False, "build_pass": False}))


if __name__ == "__main__":
    main()
