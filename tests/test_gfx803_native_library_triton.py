"""Offline recipe-boundary controls; optional exact donor checkout."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    path = ROOT / "scripts" / (name + ".py")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


lib = load("gfx803_native_library_recipe")
triton = load("gfx803_native_triton_recipe")


def library_fixture(component):
    root = lib.RECIPES[component][1]
    head = '#!/bin/sh\nset -eu\nSRC=' + root + '\n. /scripts/lib/build-jobs.sh\n'
    head += ''.join('sh /patches/' + component + '/' + n + '.sh "$SRC"\n' for n in lib.DRIVERS[component])
    head += 'jobs="$(resolve_build_jobs)"\n'
    tails = {
        'rocblas': 'python3 ./rmake.py -i -a "$ARCH" -j "$jobs" --no_hipblaslt\ncp lib/librocblas.so /opt/rocm/lib/\nobjcopy -O binary --only-section=.hip_fatbin lib/librocblas.so /tmp/rocblas_fatbin.bin\n',
        'miopen': 'CXX=/opt/rocm/bin/amdclang++ cmake .. -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH=/miopen-deps -DGPU_TARGETS="$ARCH" -DMIOPEN_USE_HIPBLASLT=Off\nmake -j"$jobs"\ncp -a lib/libMIOpen.so* /tmp/\ncp stock /opt/rocm/lib/libMIOpen.so\n',
        'rocsolver': 'cmake -S "$SRC" -B /rs-build -G Ninja -DCMAKE_BUILD_TYPE=Release -DROCM_PATH=/opt/rocm -DCMAKE_PREFIX_PATH=/opt/rocm -DCMAKE_CXX_COMPILER=/opt/rocm/bin/hipcc -DBUILD_WITH_SPARSE=OFF\ncmake --build /rs-build -j"$jobs"\ncp -a /rs-build/library/src/librocsolver.so* /tmp/\ncp stock /opt/rocm/lib/librocsolver.so\n',
        'migraphx': '/rbuild-venv/bin/rbuild build\n',
    }
    return head + tails[component]


def triton_fixture():
    return ('\n'.join('bash /patches/triton/apply-' + x + '.sh /triton-src' for x in triton.DRIVERS)
            + '\nllvm_hash="$(python3 -c true)"\n'
            'cmake -S /llvm-project/llvm -B /llvm-build -G Ninja -DLLVM_ENABLE_RTTI=ON -DLLVM_ABI_BREAKING_CHECKS=FORCE_OFF -DCMAKE_INSTALL_PREFIX=/opt/triton-llvm\n'
            'cmake --build /llvm-build --target install-distribution -j"$jobs"\n'
            'rm -rf /llvm-build /llvm-project\n'
            'test -x /opt/triton-llvm/bin/FileCheck\n'
            'echo "triton build: $jobs parallel jobs"\n'
            'cd /triton-src\nexport LLVM_SYSPATH=/opt/triton-llvm\n'
            'python3 -m build --wheel --no-isolation\nmkdir -p /wheels\ncp dist/triton*.whl /wheels/\n'
            'rm -rf /opt/triton-llvm\necho GCN3\n')


def shell_syntax(text):
    subprocess.run(["sh", "-n"], input=text, text=True, check=True)


class NativeRecipeTests(unittest.TestCase):
    def test_library_shape_and_syntax(self):
        for component in lib.RECIPES:
            with self.subTest(component=component):
                patch, build = lib.relocate(component, library_fixture(component))
                shell_syntax(patch)
                self.assertIn('$GFX803_DONOR/patches/' + component, patch)
                if component == "migraphx":
                    self.assertIsNone(build)
                else:
                    shell_syntax(build)
                    self.assertIn('$GFX803_NATIVE_PREFIX', build)
                    self.assertNotIn('/opt/rocm', build)
                    self.assertNotIn('cp stock', build)
                    if component in ('miopen', 'rocsolver'):
                        self.assertIn('cmake --install', build)
                        self.assertIn('CMAKE_INSTALL_PREFIX="$GFX803_NATIVE_PREFIX"', build)

    def test_library_refuses_changed_patch_order(self):
        for component in lib.RECIPES:
            with self.subTest(component=component), self.assertRaises(ValueError):
                lib.relocate(component, library_fixture(component).replace(lib.DRIVERS[component][0], "wrong"))

    def test_library_refuses_changed_copy_boundary(self):
        for component in ('miopen', 'rocsolver'):
            with self.subTest(component=component), self.assertRaises(ValueError):
                lib.relocate(component, library_fixture(component).replace(' /tmp/', ' /other/'))

    def test_triton_split_and_syntax(self):
        scripts = triton.split_recipe(triton_fixture())
        for script in scripts.values():
            shell_syntax(script)
        self.assertIn('install-distribution', scripts['llvm.sh'])
        self.assertIn('LLVM_ABI_BREAKING_CHECKS=FORCE_OFF', scripts['llvm.sh'])
        self.assertIn('GCN3', scripts['wheel.sh'])
        self.assertNotIn('rm -rf $GFX803_LLVM_OUTPUT', scripts['wheel.sh'])
        self.assertNotIn('rm -rf $GFX803_LLVM_SOURCE', scripts['llvm.sh'])

    def test_triton_refuses_changed_order_or_flags(self):
        for old, new in ((triton.DRIVERS[0], 'other'), ('LLVM_ENABLE_RTTI=ON', 'LLVM_ENABLE_RTTI=OFF'), ('GCN3', 'UNKNOWN')):
            with self.subTest(old=old), self.assertRaises(ValueError):
                triton.split_recipe(triton_fixture().replace(old, new))

    def test_triton_pin_is_source_owned(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / 'cmake').mkdir()
            (root / 'cmake/llvm-info.json').write_text(json.dumps({'llvm_hash': 'a' * 40, 'repository': 'triton-lang/llvm-project'}))
            triton.check_pin(root, 'triton-lang/llvm-project', 'a' * 40)
            for repo, rev in (('triton-lang/llvm-project', 'b' * 40), ('llvm/llvm-project', 'a' * 40), ('triton-lang/llvm-project', 'main')):
                with self.subTest(repo=repo, rev=rev), self.assertRaises(ValueError):
                    triton.check_pin(root, repo, rev)

    @unittest.skipUnless(os.environ.get('GFX803_SCHAKA_SOURCE'), 'exact donor checkout not supplied')
    def test_exact_donor_recipes(self):
        root = Path(os.environ['GFX803_SCHAKA_SOURCE'])
        for component, info in lib.RECIPES.items():
            with self.subTest(component=component):
                data = (root / 'scripts/build' / (component + '.sh')).read_bytes()
                self.assertEqual(lib.blob(data), info[0])
                for script in lib.relocate(component, data.decode()):
                    if script is not None:
                        shell_syntax(script)
        data = (root / triton.RECIPE).read_bytes()
        self.assertEqual(triton.blob(data), triton.BLOB)
        for script in triton.split_recipe(data.decode()).values():
            shell_syntax(script)


if __name__ == '__main__':
    unittest.main()
