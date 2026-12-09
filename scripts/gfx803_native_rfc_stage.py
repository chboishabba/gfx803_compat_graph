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
import re
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "patches/gfx803-native-rfc-series.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exact_patch_postimages(work, raw):
    """Replay existing-file LF unified hunks with unique exact preimages.

    Independent of git's line-offset search. Qualification only; unsupported
    patch forms refuse rather than acquire new source authority.
    """
    lines = raw.splitlines(keepends=True)
    result = {}
    rel = None
    count = 0
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith(b"diff --git "):
            fields = line.rstrip(b"\n").split(b" ")
            if len(fields) != 4 or not fields[2].startswith(b"a/") or fields[3] != b"b/" + fields[2][2:]:
                raise ValueError("unsupported qualification patch file operation")
            rel = fields[2][2:].decode("utf-8")
            path = work / rel
            if (Path(rel).is_absolute() or ".." in Path(rel).parts or
                    path.resolve() != path or rel in result or not path.is_file()):
                raise ValueError("invalid or duplicate qualification file: " + rel)
            data = path.read_bytes()
            if not data.endswith(b"\n") or b"\r" in data:
                raise ValueError("unsupported source line endings: " + rel)
            result[rel] = data.splitlines(keepends=True)
        elif line.startswith(b"@@ "):
            m = re.match(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
            if not m or rel is None:
                raise ValueError("malformed qualification hunk")
            oc, nc = int(m[2] or 1), int(m[4] or 1)
            if not oc:
                raise ValueError("unanchored qualification hunk")
            old, new = [], []
            i += 1
            while i < len(lines) and (len(old) < oc or len(new) < nc):
                row = lines[i]
                if row[:1] not in (b" ", b"-", b"+") or not row.endswith(b"\n"):
                    raise ValueError("incomplete qualification hunk: " + rel)
                if row[:1] != b"+":
                    old.append(row[1:])
                if row[:1] != b"-":
                    new.append(row[1:])
                i += 1
            if len(old) != oc or len(new) != nc:
                raise ValueError("qualification hunk count mismatch: " + rel)
            current = result[rel]
            hits = [k for k, row in enumerate(current) if row == old[0]
                    and current[k:k + oc] == old]
            if len(hits) != 1:
                raise ValueError("qualification hunk has %d exact preimages: %s" % (len(hits), rel))
            current[hits[0]:hits[0] + oc] = new
            count += 1
            continue
        elif line.startswith(b"\\ No newline"):
            raise ValueError("unsupported qualification patch line ending")
        i += 1
    if not result or not count:
        raise ValueError("empty qualification patch")
    return count, {rel: hashlib.sha256(b"".join(rows)).hexdigest()
                   for rel, rows in result.items()}


def stage(target, source, destination, *, full_tree=False, qualification=False, drm_retirement=False):
    manifest_raw = MANIFEST.read_bytes()
    manifest_sha = hashlib.sha256(manifest_raw).hexdigest()
    series = json.loads(manifest_raw)[target]
    exact = target == "linux" and (qualification or drm_retirement)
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
            raw = patch.read_bytes()
            entry = {"name": patch.name, "sha256": hashlib.sha256(raw).hexdigest()}
            if exact:
                count, expected = exact_patch_postimages(work, raw)
            for flags in (["--check"], []):
                subprocess.run(["git", "apply", *flags, str(patch.resolve())],
                               cwd=work, env=env, check=True, timeout=90)
            if digest(patch) != entry["sha256"]:
                raise ValueError("patch changed during staging: " + patch.name)
            if exact:
                for rel, sha in expected.items():
                    if digest(work / rel) != sha:
                        raise ValueError("exact replay/git postimage mismatch: " + rel)
                entry["exact_context_hunks"] = count
                entry["exact_context_postimages"] = expected
            applied.append(entry)
        if digest(MANIFEST) != manifest_sha:
            raise ValueError("manifest changed during staging")
        outputs = {str(rel): digest(work / rel) for rel in sorted(touched)}
        receipt = {"schema": 1, "target": target, "reference": series["reference"],
                   "input_source": str(source), "patches": applied,
                   "full_tree": full_tree, "manifest_sha256": manifest_sha,
                   "exact_context_replay": exact,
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
