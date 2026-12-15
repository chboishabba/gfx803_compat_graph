"""SG escrow source guards plus CPU-only control-flow fixture."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/linux/gfx803-hmm-mapped-sg-escrow-candidate.patch"
FIXTURE = ROOT / "tests/fixtures/gfx803_hmm_mapped_sg_escrow.c"

class MappedSgEscrowTest(unittest.TestCase):
    def test_source_guards(self):
        added = "\n".join(row[1:] for row in PATCH.read_text().splitlines()
                          if row.startswith("+") and not row.startswith("+++"))
        self.assertEqual(added.count("WARN_ON_ONCE(batch->dma_sg || batch->dma_device)"), 2)
        self.assertIn("gtt->userptr_dma_mapped != !!gtt->physical_pin->dma_sg", added)
        self.assertIn("gtt->physical_pin->dma_sg != ttm->sg", added)
        self.assertIn("gtt->physical_pin->dma_device != adev->dev", added)
        self.assertIn("gtt->physical_pin->dma_direction != direction", added)
        self.assertLess(added.index("gtt->physical_pin->dma_sg = ttm->sg;"),
                        added.index("WRITE_ONCE(gtt->physical_published, true);"))
        self.assertIn("ttm->sg = NULL;\n\t\treturn;", added)
        for forbidden in ("dma_unmap_sgtable(", "sg_free_table(", "put_device("):
            self.assertNotIn(forbidden, added)

    def test_source_equivalent_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "sg-owner"
            subprocess.run(["cc", "-std=c11", "-O1", "-Wall", "-Wextra", "-Werror",
                            str(FIXTURE), "-o", str(exe)], check=True, timeout=30)
            out = subprocess.check_output([str(exe)], text=True, timeout=30)
            self.assertIn("17/17 source-equivalent SG ownership control checks passed", out)

if __name__ == "__main__":
    unittest.main()
