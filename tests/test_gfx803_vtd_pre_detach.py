"""Exercise the actual pre-detach candidate regions with CPU-only stubs."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-vtd-pre-detach-completion-candidate.patch"
FIXTURE = ROOT / "tests/fixtures/gfx803_vtd_pre_detach.c"


def postimage(text, path):
    prefix = f"a/{path} b/{path}\n"
    sections = [s for s in text.split("diff --git ")[1:] if s.startswith(prefix)]
    if len(sections) != 1:
        raise ValueError("missing or duplicate source section: " + path)
    lines = sections[0].splitlines()
    hunks = [i for i, line in enumerate(lines) if line.startswith("@@ ")]
    if len(hunks) != 1:
        raise ValueError("expected single contextual source hunk")
    return "\n".join(line[1:] for line in lines[hunks[0]+1:]
                     if line.startswith((" ", "+"))) + "\n"


def regions(text):
    generic = postimage(text, "drivers/iommu/iommu.c")
    start = generic.index("/* Fallible preparation only.")
    end = generic.index("EXPORT_SYMBOL_GPL(pci_dev_terminal_dma_block);", start)
    generic = generic[start:end+len("EXPORT_SYMBOL_GPL(pci_dev_terminal_dma_block);")] + "\n"
    intel = postimage(text, "drivers/iommu/intel/iommu.c")
    intel = intel[intel.index("/* Legacy VT-d only:"):intel.index("static int blocking_domain_attach_dev(")]
    remove = postimage(text, "drivers/gpu/drm/amd/amdgpu/amdgpu_drv.c")
    if "amdgpu_amdkfd_terminal_dma_isolate(" in remove:
        raise ValueError("mandatory removal still invokes fallible preparation")
    return generic, intel


class PreDetachTest(unittest.TestCase):
    def test_native_leaf_order_with_stubs(self):
        generic, intel = regions(PATCH.read_text())
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "generic.c").write_text(generic)
            (d / "intel.c").write_text(intel)
            executable = d / "test"
            subprocess.run(["cc", "-std=gnu11", "-O2", "-Wall", "-Wextra",
                            "-Werror", "-Wno-unused-parameter", "-I", str(d),
                            str(FIXTURE), "-o", str(executable)], check=True, timeout=30)
            result = subprocess.check_output([str(executable)], text=True, timeout=30)
            self.assertIn("21 fallible call boundaries; 14 intermediate changes; "
                          "6 scope refusals; 2 success/repeat controls", result)
            print(result, end="")


if __name__ == "__main__":
    unittest.main()
