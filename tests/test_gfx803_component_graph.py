import copy
from pathlib import Path
import subprocess
import tempfile
import unittest

from scripts.gfx803_component_graph import (
    COMPONENTS, PIN_SOURCES, impacted_components, parse_pins, source_manifest,
    recipe_owners, recipe_changes, clean_recipe_root, compare_plans,
)

PINS = {name: "a" * 40 for name in PIN_SOURCES}


class PinnedComponentGraphTests(unittest.TestCase):
    def test_parses_schaka_eight_pins(self):
        line = " ".join(name + "=" + sha for name, sha in PINS.items())
        self.assertEqual(parse_pins(line), PINS)

    def test_rejects_missing_duplicate_and_moving_ref(self):
        tokens = [name + "=" + sha for name, sha in PINS.items()]
        with self.assertRaisesRegex(ValueError, "expected 8"):
            parse_pins(" ".join(tokens[:-1]))
        with self.assertRaises(ValueError):
            parse_pins(" ".join(tokens[:-1] + [tokens[0]]))
        tokens[0] = list(PIN_SOURCES)[0] + "=main"
        with self.assertRaisesRegex(ValueError, "exact commit SHA"):
            parse_pins(" ".join(tokens))
        with self.assertRaises(ValueError):
            parse_pins("unrecorded")

    def test_no_source_change_rebuilds_nothing(self):
        self.assertEqual(impacted_components(PINS, PINS), [])

    def test_rocm_libraries_pin_invalidates_downstream_but_not_triton(self):
        latest = dict(PINS, ROCM_LIBRARIES_REF="b" * 40)
        rebuild = impacted_components(PINS, latest)
        self.assertEqual(rebuild, [
            "rocblas", "miopen", "rocsolver", "sgemm-shim", "migraphx", "pytorch",
            "torchvision", "torchaudio", "ort", "vllm", "final",
        ])
        self.assertNotIn("rocr-clr", rebuild)
        self.assertNotIn("triton", rebuild)

    def test_vision_pin_only_invalidates_final_and_vision(self):
        latest = dict(PINS, TORCHVISION_REF="b" * 40)
        self.assertEqual(impacted_components(PINS, latest),
                         ["torchvision", "final"])

    def test_triton_pin_only_invalidates_triton_and_final(self):
        latest = dict(PINS, TRITON_REF="b" * 40)
        self.assertEqual(impacted_components(PINS, latest),
                         ["triton", "final"])

    def test_shim_source_change_rebuilds_shim_and_final_only(self):
        self.assertEqual(impacted_components(PINS, PINS, changed_components=("sgemm-shim",)),
                         ["sgemm-shim", "final"])

    def test_base_change_rebuilds_all_in_topological_order(self):
        self.assertEqual(impacted_components(PINS, PINS, base_changed=True), list(COMPONENTS))
        seen = set()
        for name, entry in COMPONENTS.items():
            self.assertTrue(set(entry["needs"]) <= seen)
            seen.add(name)

    def test_unknown_recipe_refused(self):
        with self.assertRaises(ValueError):
            impacted_components(PINS, PINS, changed_components=("unknown",))

    def test_recipe_ownership(self):
        self.assertEqual(recipe_owners("patches/rocblas/sgemm-shim/a.hip"), {"sgemm-shim"})
        self.assertEqual(recipe_owners("patches/pytorch/new.patch"), {"pytorch"})
        self.assertEqual(recipe_owners("scripts/build/torch-companion.sh"), {"torchvision", "torchaudio"})
        self.assertEqual(recipe_owners("docker-bake.hcl"), {"python-base"})
        self.assertEqual(recipe_owners("unknown-build-input"), {"python-base"})

    def test_exact_recipe_commit_delta_and_unknown_base(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            def git(*args):
                return subprocess.check_output(["git", "-C", d, *args], stderr=subprocess.DEVNULL).decode().strip()
            git("init")
            git("config", "user.email", "test@example.invalid")
            git("config", "user.name", "Test")
            f = root / "patches/rocblas/sgemm-shim/a.hip"
            f.parent.mkdir(parents=True)
            f.write_text("old")
            git("add", ".")
            git("commit", "-m", "old")
            old = git("rev-parse", "HEAD")
            f.write_text("new")
            git("commit", "-am", "new")
            new = git("rev-parse", "HEAD")
            self.assertEqual(clean_recipe_root(root, new), root.resolve())
            paths, owners = recipe_changes(root, old, new)
            self.assertEqual(paths, ["patches/rocblas/sgemm-shim/a.hip"])
            self.assertEqual(owners, {"sgemm-shim"})
            a, b = source_manifest(PINS, old), source_manifest(PINS, new)
            base = "rocm/dev-ubuntu-26.04@sha256:" + "a" * 64
            a["prospective_base_image"] = b["prospective_base_image"] = base
            self.assertEqual(compare_plans(a, b, root)["invalidated_components"],
                             ["sgemm-shim", "final"])
            self.assertEqual(compare_plans(a, b)["invalidated_components"], list(COMPONENTS))
            b["prospective_base_image"] = None
            self.assertEqual(compare_plans(a, b, root)["invalidated_components"], list(COMPONENTS))
            f.write_text("dirty")
            with self.assertRaises(ValueError):
                clean_recipe_root(root, new)

    def test_cannot_invent_build_or_reproducibility_receipt(self):
        m = source_manifest(PINS, "c" * 40)
        self.assertEqual(m["state"], "source-graph-only-not-native-build")
        self.assertEqual(m["sources"]["ROCM_SYSTEMS_REF"]["rev"], "a" * 40)
        self.assertEqual(set(m["components"]), set(COMPONENTS))


if __name__ == "__main__":
    unittest.main()
