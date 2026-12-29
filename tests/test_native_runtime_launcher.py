"""Test the installed native launcher template with a CPU-only interpreter stub."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / 'scripts/gfx803-native-python.in'


class NativeRuntimeLauncher(unittest.TestCase):
    def test_environment_and_arguments(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            runtime = root / 'runtime'
            (runtime / 'bin').mkdir(parents=True)
            # Use an executable shell stub, avoiding real Python loader paths.
            py = runtime / 'bin/python'
            py.write_text('#!/bin/bash\nprintf "%s\\n" "$PYTHONPATH" "$LD_LIBRARY_PATH" "$LD_PRELOAD" "$ROCM_PATH" "$HIP_PATH" "$PYTHONNOUSERSITE" "$TORCH_BLAS_PREFER_HIPBLASLT" "${AMDSMI_LIB_OVERRIDE-unset}" "${PYTHONHOME-unset}" "${PYTHONUSERBASE-unset}" "${PYTHONSTARTUP-unset}" "${LD_AUDIT-unset}" "$HIP_VISIBLE_DEVICES" "$ROCR_VISIBLE_DEVICES" "$CUDA_VISIBLE_DEVICES" "$HIP_LAUNCH_BLOCKING" "$@"\n')
            py.chmod(0o755)
            for amd in ('', str(root / 'amd/lib/libamd_smi.so')):
                with self.subTest(amd=amd):
                    values = dict(bash='/usr', out=str(root/'out'),
                                  migDirs=str(root/'mig'), prefix=str(root/'prefix'),
                                  amdSmiLib=amd, runtimePython=str(runtime))
                    # No actual shared library is loaded in the stub. The
                    # dynamic loader warns about the deliberately absent shim.
                    script = TEMPLATE.read_text()
                    for key, val in values.items():
                        script = script.replace('@'+key+'@', val)
                    launcher = root/'launcher'
                    launcher.write_text(script)
                    launcher.chmod(0o755)
                    env = dict(os.environ, PYTHONPATH='/wrong', PYTHONHOME='/wrong',
                               PYTHONUSERBASE='/wrong', PYTHONSTARTUP='/wrong',
                               LD_LIBRARY_PATH='/wrong', AMDSMI_LIB_OVERRIDE='/wrong',
                               HIP_VISIBLE_DEVICES='0', ROCR_VISIBLE_DEVICES='1',
                               CUDA_VISIBLE_DEVICES='', HIP_LAUNCH_BLOCKING='1')
                    env.pop('LD_PRELOAD', None)
                    env.pop('LD_AUDIT', None)
                    res = subprocess.run([str(launcher), '-c', 'a b', ''], env=env,
                                         capture_output=True, text=True, check=True, timeout=10)
                    expected = [f'{root}/out/site:{root}/mig:{root}/prefix/lib:{root}/prefix/share/amd_smi',
                                f'{root}/prefix/lib:{root}/out/site/torch/lib',
                                f'{root}/prefix/lib/libgfx803_sgemm_shim.so',
                                f'{root}/prefix', f'{root}/prefix', '1', '0', amd or 'unset',
                                'unset', 'unset', 'unset', 'unset', '0', '1', '', '1', '-c', 'a b', '']
                    self.assertEqual(res.stdout.splitlines(), expected)

if __name__ == '__main__':
    unittest.main()
