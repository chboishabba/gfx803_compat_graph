import json
from pathlib import Path
import tempfile
import unittest

from scripts.gfx803_native_shim_recipe import (
    OWNERS, git_blob, relocate, stage, unique_tool, linked_dependencies,
)

# Small shape fixture for relocation only. No upstream code is vendored.
RECIPE = '''SHIM=/opt/rocm/lib/libgfx803_sgemm_shim.so
hipcc -O2 -fPIC -shared "--offload-arch=$ARCH" -I/opt/rocm/include /patches/rocblas/sgemm-shim/a.cpp /patches/rocblas/sgemm-shim/b.hip -o "$SHIM" -L/opt/rocm/lib -Wl,-rpath,/opt/rocm/lib
grep -q "sb-takeover-no-algo-gate"
grep -q "f16-takeover"
grep -q "f16-map-nm"
'''


class NativeShimRecipeTests(unittest.TestCase):
    def test_git_blob_identity(self):
        self.assertEqual(git_blob(b""), "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391")

    def test_only_paths_relocated(self):
        out = relocate(RECIPE)
        self.assertIn('"$GFX803_HIPCC" -O2 -fPIC -shared "--offload-arch=$ARCH"', out)
        self.assertIn('-L$ROCM_PATH/lib -Wl,-rpath,$ROCM_PATH/lib', out)
        self.assertNotIn("/opt/rocm", out)
        self.assertEqual(out.count("grep -q"), 3)

    def test_recipe_drift_refused(self):
        for bad in (RECIPE.replace("-O2", "-O0"), RECIPE.replace("f16-map-nm", "missing"),
                    RECIPE + "/opt/rocm\n", RECIPE.replace("hipcc", "clang")):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    relocate(bad)

    def test_wrong_source_does_not_stage(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            wrong = root / "bad"
            wrong.write_text("not original")
            m = root / "source-map.json"
            m.write_text(json.dumps({k: str(wrong) for k in OWNERS}))
            with self.assertRaises(ValueError):
                stage(m, root / "out")
            self.assertFalse((root / "out").exists())

    def test_tool_aliases_and_ambiguity(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            a = root / "a"
            a.write_text("#!/bin/sh\n")
            a.chmod(0o755)
            (root / "b").symlink_to(a)
            self.assertEqual(unique_tool(root, ["a", "b"]), a)
            (root / "b").unlink()
            (root / "b").write_text("different")
            (root / "b").chmod(0o755)
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                unique_tool(root, ["a", "b"])

    def test_host_and_unresolved_loader_dependencies_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = root / "librocblas.so"
            p.write_bytes(b"")
            for row in ("libmissing.so => not found", f"librocblas.so => {p} (0x123)"):
                with self.assertRaises(ValueError):
                    linked_dependencies(row, root, p)


if __name__ == "__main__":
    unittest.main()
