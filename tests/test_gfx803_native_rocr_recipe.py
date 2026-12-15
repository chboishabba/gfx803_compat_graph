"""Offline relocation controls; real donor available via GFX803_SCHAKA_SOURCE."""
import importlib.util
import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "scripts/gfx803_native_rocr_recipe.py"
spec = importlib.util.spec_from_file_location("gfx803_native_rocr_recipe", SRC)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def fixture():
    return ('#!/bin/sh\nset -eu\nSRC=/rocm-systems-src\n'
            '. /scripts/lib/build-jobs.sh\nfor p in \\\n'
            + ' \\\n'.join('    ' + x for x in mod.ORDER)
            + '\ndo\n    sh "/patches/rocm-systems/${p}.sh" "$SRC"\ndone\n'
            'jobs="$(resolve_build_jobs)"\n'
            'cmake -S "$SRC/projects/rocr-runtime" -DCMAKE_INSTALL_PREFIX=/opt/rocm\n'
            'cmake -S "$SRC/projects/clr" -DCMAKE_PREFIX_PATH=/opt/rocm '
            '-DCMAKE_INSTALL_PREFIX=/opt/rocm -DCLR_BUILD_HIP=ON -DCLR_BUILD_OCL=OFF\n')


class NativeRocrRecipeTests(unittest.TestCase):
    def check_relocation(self, original):
        patch, build = mod.relocate(original)
        self.assertNotIn("cmake -S", patch)
        self.assertIn('"$GFX803_DONOR/patches/rocm-systems/', patch)
        self.assertLess(build.index("projects/rocr-runtime"), build.index("projects/clr"))
        self.assertIn('"-DCMAKE_PREFIX_PATH=$GFX803_NATIVE_PREFIX;$GFX803_BOOTSTRAP_PREFIX"', build)
        self.assertIn("-DCLR_BUILD_HIP=ON", build)
        self.assertIn("-DCLR_BUILD_OCL=OFF", build)
        self.assertNotIn("/opt/rocm", build)
        for script in (patch, build):
            subprocess.run(["sh", "-n"], input=script, text=True, check=True)

    def test_relocation_and_shell_syntax(self):
        self.check_relocation(fixture())

    def test_changed_order_and_boundaries_refused(self):
        original = fixture()
        for wrong in (original.replace(mod.ORDER[0], "wrong"),
                      original.replace('jobs="$(resolve_build_jobs)"', ''),
                      original.replace("-DCMAKE_PREFIX_PATH=/opt/rocm", "-DCMAKE_PREFIX_PATH=/wrong"),
                      original.replace("SRC=/rocm-systems-src", "SRC=/other")):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                mod.relocate(wrong)

    @unittest.skipUnless(os.environ.get("GFX803_SCHAKA_SOURCE"), "exact original donor not provided")
    def test_exact_original_donor(self):
        donor = Path(os.environ["GFX803_SCHAKA_SOURCE"])
        recipe = (donor / mod.RECIPE).read_bytes()
        self.assertEqual(mod.blob(recipe), mod.OWNERS[mod.RECIPE])
        self.assertEqual(mod.blob((donor / mod.JOBS).read_bytes()), mod.OWNERS[mod.JOBS])
        self.check_relocation(recipe.decode())


if __name__ == "__main__":
    unittest.main()
