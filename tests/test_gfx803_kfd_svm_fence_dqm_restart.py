"""CPU-only tests for SVM fence-status propagation and internal DQM gates.

Exercise the exact patch-owned SVM fence block under a fake fence signal
provider; no GPU, kernel module, physical retirement or kernel linked test.
"""
from pathlib import Path
import json
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH_SVM = ROOT / "patches/linux/gfx803-kfd-svm-fence-status-consumer-candidate.patch"
PATCH_DQM = ROOT / "patches/linux/gfx803-kfd-internal-queue-restart-seal-candidate.patch"
MANIFEST = ROOT / "patches/gfx803-native-rfc-series.json"


class SvmFenceAndDqm(unittest.TestCase):
    def test_ordered_source_dqm_admission(self):
        names = json.loads(MANIFEST.read_text())["linux"]["drm_qualification_patches"]
        self.assertLess(names.index(PATCH_SVM.name), names.index(PATCH_DQM.name))
        s = PATCH_DQM.read_text()
        self.assertEqual(s.count("diff --git a/"), 1)
        self.assertIn("int first_error = 0;", s)
        self.assertIn("resume_error = err;", s)
        self.assertIn("return first_error ? first_error : total_resumed;", s)
        self.assertIn("amdgpu_amdkfd_gpuvm_userptr_halted(pdd->process->kgd_process_info)", s)
        self.assertIn("struct device_process_node *node;", s)
        self.assertIn("return -ESHUTDOWN;", s)
        self.assertIn("retval = -ESHUTDOWN;", s)
        self.assertIn("return -ESHUTDOWN;", s)
        # No no-ID-array success count may survive a failed resume.
        self.assertIn("if (err) {", s)
        self.assertIn("resume_error = err;", s)

    def test_native_svm_fence_status_block(self):
        patch = PATCH_SVM.read_text()
        self.assertEqual(patch.count("diff --git "), 1)
        self.assertEqual(patch.count("+\t\t\tif (!r) {"), 2)
        self.assertEqual(patch.count("+\t\t\t\tr = status > 0 ? 0 : (status < 0 ? status : -EIO);"), 2)
        section = patch.split("diff --git a/", 1)[1]
        # Reconstruct the C postimage of the first hunk, including context.
        first = section.split("@@ ", 2)[-1].split("\n@@ ", 1)[0]
        # The precise block is identified by the first native wait call.
        post = "\n".join(line[1:] for line in section.splitlines()
                         if line[:1] in (" ", "+"))
        start = post.index("\t\tif (fence) {")
        # Parse balanced braces to keep the source fragment, not a new model.
        begin = post.index("{", start)
        depth, stop = 0, None
        for i in range(begin, len(post)):
            if post[i] == "{":
                depth += 1
            elif post[i] == "}":
                depth -= 1
                if depth == 0:
                    stop = i + 1
                    break
        self.assertIsNotNone(stop)
        block = post[start:stop]
        self.assertIn("dma_fence_get_status(fence)", block)
        self.assertIn("dma_fence_wait(fence, false)", block)
        self.assertLess(block.index("dma_fence_get_status(fence)"),
                        block.index("dma_fence_put(fence)"))
        head = r"""
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <stdbool.h>
struct dma_fence { int status; int refs; };
static int wait_result;
static int dma_fence_wait(struct dma_fence *f, bool intr) {
    (void)f; (void)intr;
    return wait_result;
}
static int dma_fence_get_status(struct dma_fence *f) {
    return f->status;
}
static void dma_fence_put(struct dma_fence *f) {
    assert(f->refs == 1);
    f->refs = 0;
}
static int checked_svm_fence(struct dma_fence *fence) {
    int r = 0;
    for (int once=0; once < 1; ++once) {
"""
        tail = r"""
    }
    return r;
}
int main(void) {
    struct dma_fence f = {.status=1,.refs=1};
    assert(checked_svm_fence(&f) == 0 && f.refs == 0);
    f.status=-EIO; f.refs=1;
    assert(checked_svm_fence(&f) == -EIO && f.refs == 0);
    f.status=0; f.refs=1;
    assert(checked_svm_fence(&f) == -EIO && f.refs == 0);
    wait_result = -ETIMEDOUT; f.refs=1; f.status=1;
    assert(checked_svm_fence(&f) == -ETIMEDOUT && f.refs == 0);
    puts("four native SVM fence statuses PASS");
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            source, binary = Path(tmp) / "status.c", Path(tmp) / "status"
            source.write_text(head + block + "\n" + tail)
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            str(source), "-o", str(binary)], check=True, timeout=30)
            out = subprocess.run([str(binary)], check=True,
                                 capture_output=True, text=True, timeout=30)
            self.assertIn("four native SVM fence statuses PASS", out.stdout)


if __name__ == "__main__":
    unittest.main()
