#!/usr/bin/env python3
"""Exact Schaka ROCm 10.1 component pin parser and incremental build planner.

Source provenance: Schaka/rocm-gfx803 scripts/ci/resolve-pins.sh, the
docker-bake.hcl component topology and build-pipeline.yml. This parser
rejects unrecorded/malformed/partial pins. It does NOT build ROCm.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

PIN_SOURCES = {
    "ROCM_SYSTEMS_REF": "ROCm/rocm-systems",
    "ROCM_LIBRARIES_REF": "ROCm/rocm-libraries",
    "MIGRAPHX_REF": "ROCm/AMDMIGraphX",
    "PYTORCH_REF": "ROCm/pytorch",
    "TORCHVISION_REF": "pytorch/vision",
    "TORCHAUDIO_REF": "ROCm/audio",
    "ORT_VERSION": "microsoft/onnxruntime",
    "TRITON_REF": "triton-lang/triton",
}
SHA = re.compile(r"^[0-9a-f]{40}$")
# Ordered topologically, matching Schaka's component-level source pipeline.
COMPONENTS = {
    "python-base": {"pins": [], "needs": []},
    "rocr-clr": {"pins": ["ROCM_SYSTEMS_REF"], "needs": ["python-base"]},
    "rocblas": {"pins": ["ROCM_LIBRARIES_REF"], "needs": ["python-base", "rocr-clr"]},
    "miopen": {"pins": ["ROCM_LIBRARIES_REF"], "needs": ["python-base", "rocr-clr"]},
    "rocsolver": {"pins": ["ROCM_LIBRARIES_REF"], "needs": ["python-base", "rocblas"]},
    "sgemm-shim": {"pins": [], "needs": ["rocblas"]},
    "migraphx": {"pins": ["MIGRAPHX_REF"], "needs": ["python-base", "rocblas", "miopen", "rocsolver"]},
    "pytorch": {"pins": ["PYTORCH_REF"], "needs": ["python-base", "migraphx"]},
    "torchvision": {"pins": ["TORCHVISION_REF"], "needs": ["pytorch"]},
    "torchaudio": {"pins": ["TORCHAUDIO_REF"], "needs": ["pytorch"]},
    "ort": {"pins": ["ORT_VERSION"], "needs": ["python-base", "migraphx"]},
    "triton": {"pins": ["TRITON_REF"], "needs": ["python-base"]},
    "vllm": {"pins": [], "needs": ["python-base", "pytorch"]},
    "final": {"pins": [], "needs": [
        "python-base", "rocr-clr", "miopen", "rocsolver", "sgemm-shim",
        "migraphx", "pytorch", "torchvision", "torchaudio", "ort", "triton", "vllm"]},
}



def parse_pins(stamped: str) -> dict[str, str]:
    if not isinstance(stamped, str):
        raise ValueError("source pin label must be a string")
    result: dict[str, str] = {}
    parts = stamped.split()
    if len(parts) != len(PIN_SOURCES):
        raise ValueError(f"expected {len(PIN_SOURCES)} fully resolved source pins")
    for part in parts:
        if part.count("=") != 1:
            raise ValueError("malformed source pin assignment")
        name, value = part.split("=", 1)
        if name not in PIN_SOURCES or name in result:
            raise ValueError("unexpected or duplicate source pin " + name)
        if not SHA.fullmatch(value):
            raise ValueError("source pin must be exact commit SHA: " + name)
        result[name] = value
    if set(result) != set(PIN_SOURCES):
        raise ValueError("missing required source pins")
    return result


def impacted_components(old: dict[str, str], new: dict[str, str], *,
                        changed_components=(), base_changed=False) -> list[str]:
    if set(old) != set(PIN_SOURCES) or set(new) != set(PIN_SOURCES):
        raise ValueError("impact planning requires complete pin dictionaries")
    changed = {k for k in PIN_SOURCES if old[k] != new[k]}
    affected = set(changed_components)
    if not affected <= set(COMPONENTS):
        raise ValueError("unknown changed build recipe")
    if base_changed:
        affected.add("python-base")
    for name, details in COMPONENTS.items():
        if changed.intersection(details["pins"]):
            affected.add(name)
        if any(dep in affected for dep in details["needs"]):
            affected.add(name)
    return [name for name in COMPONENTS if name in affected]


def source_manifest(pins: dict[str, str], schaka_sha: str) -> dict:
    if not SHA.fullmatch(schaka_sha):
        raise ValueError("missing Schaka's exact own source commit")
    if set(pins) != set(PIN_SOURCES):
        raise ValueError("incomplete source pin graph")
    for value in pins.values():
        if not SHA.fullmatch(value):
            raise ValueError("nonimmutable component source ref")
    return {
        "schema_version": 1, "state": "source-graph-only-not-native-build",
        "source_repo": "Schaka/rocm-gfx803", "source_revision": schaka_sha,
        "sources": {k: {"repo": PIN_SOURCES[k], "rev": pins[k]}
                    for k in PIN_SOURCES},
        "components": COMPONENTS,
        "notes": [
            "The base ROCm compiler/OS image digest remains a distinct lock.",
            "Patch inventory and build-time inputs must be preserved from Schaka.",
            "This graph defines rebuild impact only; no native Nix builds are claimed.",
        ],
    }


# Logical build-recipe ownership at the inspected Schaka Bake topology.
# Changes to the shared Bake graph / dependency machinery or unrecognized
# paths invalidate conservatively. This is not a claim about Docker cache keys.
BASE_REF = re.compile(r"^(?:docker\.io/)?rocm/dev-ubuntu-26\.04@sha256:[0-9a-f]{64}$")
PATCH_OWNERS = {
    "rocm-systems": "rocr-clr", "rocblas": "rocblas", "miopen": "miopen",
    "rocsolver": "rocsolver", "migraphx": "migraphx",
    "pytorch": "pytorch", "triton": "triton",
}


def recipe_owners(path):
    # The rocBLAS recipe does not compile the independent shim sources;
    # the final image takes the shim from its own target.
    if path.startswith("patches/rocblas/sgemm-shim/"):
        return {"sgemm-shim"}
    if path.startswith("patches/"):
        parts = path.split("/", 2)
        if len(parts) == 3 and parts[1] in PATCH_OWNERS:
            return {PATCH_OWNERS[parts[1]]}
    if path.startswith("docker/") and path.endswith(".Dockerfile"):
        name = path[len("docker/"):-len(".Dockerfile")]
        if name in COMPONENTS:
            return {name}
    if path.startswith("scripts/build/") and path.endswith(".sh"):
        name = path[len("scripts/build/"):-len(".sh")]
        if name == "torch-companion":
            return {"torchvision", "torchaudio"}
        if name.startswith("final-"):
            return {"final"}
        if name in COMPONENTS:
            return {name}
    if path.startswith("vllm/"):
        return {"vllm"}
    # Explicitly retain provenance-only changes in the final assembly.
    # Unrecognized paths, including shared scripts and bake config, are
    # deliberately not considered harmless.
    if path in {"README.md", "AGENTS.md", "CLAUDE.md", "LICENSE", "LICENSE.md"}:
        return {"final"}
    return {"python-base"}


def git_read(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], timeout=30)


def clean_recipe_root(root, revision):
    root = Path(root).resolve(strict=True)
    if not SHA.fullmatch(revision):
        raise ValueError("recipe revision must be exact commit SHA")
    if git_read(root, "rev-parse", "HEAD").decode().strip() != revision:
        raise ValueError("recipe checkout does not match declared revision")
    if git_read(root, "status", "--porcelain", "--untracked-files=all"):
        raise ValueError("recipe checkout must be clean")
    return root


def recipe_changes(root, old, new):
    if not SHA.fullmatch(old) or not SHA.fullmatch(new):
        raise ValueError("both recipe endpoints must be immutable commits")
    for rev in (old, new):
        if git_read(root, "rev-parse", rev + "^{commit}").decode().strip() != rev:
            raise ValueError("recipe endpoint is not the declared commit")
    raw = git_read(root, "diff", "--no-renames", "--name-only", "-z", old, new, "--")
    paths = sorted(p.decode("utf-8", errors="strict") for p in raw.split(b"\0") if p)
    owners = set()
    for path in paths:
        owners.update(recipe_owners(path))
    return paths, owners


def compare_plans(previous, current, root=None):
    old = {key: obj["rev"] for key, obj in previous["sources"].items()}
    new = {key: obj["rev"] for key, obj in current["sources"].items()}
    prior_base = previous.get("prospective_base_image")
    base = current.get("prospective_base_image")
    base_changed = (not isinstance(prior_base, str) or not BASE_REF.fullmatch(prior_base)
                    or not isinstance(base, str) or not BASE_REF.fullmatch(base)
                    or prior_base != base or previous.get("components") != current["components"])
    paths, owners = [], set()
    if not base_changed and previous["source_revision"] != current["source_revision"]:
        if root is None:
            base_changed = True
        else:
            paths, owners = recipe_changes(root, previous["source_revision"], current["source_revision"])
    return {
        "invalidated_components": impacted_components(old, new,
            changed_components=owners, base_changed=base_changed),
        "changed_recipe_paths": paths,
        "changed_recipe_owners": sorted(owners),
        "conservative_full_invalidation": base_changed or "python-base" in owners,
        "historical_base_image_proven": False,
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidate", required=True,
                   help="manifest after actual Schaka OCI import")
    p.add_argument("--out", required=True)
    p.add_argument("--compare", help="optional previous source-graph JSON")
    p.add_argument("--recipe-root", type=Path, help="clean exact Schaka recipe checkout for prospective builds")
    p.add_argument("--recipe-revision", help="exact planned recipe revision; defaults to imported revision")
    p.add_argument("--base-image", help="prospective immutable base SDK image (not final OCI digest)")
    args = p.parse_args()
    candidate = json.loads(Path(args.candidate).read_text())
    provenance = candidate.get("provenance") or {}
    pins = parse_pins(provenance.get("published_component_pins"))
    revision = args.recipe_revision or candidate["upstream_revision"]
    if bool(args.recipe_root) != bool(args.base_image) or (args.recipe_revision and not args.recipe_root):
        p.error("prospective recipe plan requires --recipe-root and --base-image")
    root = None
    if args.recipe_root:
        if not BASE_REF.fullmatch(args.base_image):
            p.error("expected immutable ROCm base SDK image reference")
        root = clean_recipe_root(args.recipe_root, revision)
    manifest = source_manifest(pins, revision)
    manifest["imported_source_revision"] = candidate["upstream_revision"]
    manifest["prospective_base_image"] = args.base_image
    manifest["historical_base_image_proven"] = False
    if args.compare:
        prev = json.loads(Path(args.compare).read_text())
        manifest.update(compare_plans(prev, manifest, root))
    target = Path(args.out)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    print(str(target))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
