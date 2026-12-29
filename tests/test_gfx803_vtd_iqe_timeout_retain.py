"""Compile the actual candidate reclaim leaf against a synthetic QI ring."""
import pathlib
import re
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]

class TimeoutRetain(unittest.TestCase):
    def test_original_batch_not_reused_after_failed_drain(self):
        patch = (ROOT / "patches/linux/gfx803-vtd-iqe-timeout-retain-candidate.patch").read_text()
        hunk = re.split(r"^@@ .*@@.*$", patch, flags=re.M)[-1]
        post = "\n".join(line[1:] for line in hunk.splitlines() if line.startswith((" ", "+")))
        start = post.index("\t/* A failed IQE drain")
        end = post.index("\treclaim_free_desc(qi);", start) + len("\treclaim_free_desc(qi);")
        leaf = post[start:end] + "\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp)
            (path / "qi_leaf.inc").write_text(leaf)
            binary = path / "check"
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O2",
                "-I", tmp, str(ROOT / "tests/fixtures/gfx803_vtd_iqe_timeout_retain.c"),
                "-o", str(binary)], check=True)
            result = subprocess.check_output([str(binary)], text=True)
            self.assertIn("129536 contiguous ring reclamation controls PASS", result)
