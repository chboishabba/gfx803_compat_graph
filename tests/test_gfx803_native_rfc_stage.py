import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import gfx803_native_rfc_stage as stage


class StageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / 'source'
        self.source.mkdir()
        (self.source / 'a.c').write_text('before\nold\nafter\n')
        (self.source / 'Makefile').write_text('all:\n\ttrue\n')
        (self.source / '.git').mkdir()
        p = self.root / 'patches/linux'
        p.mkdir(parents=True)
        self.manifest = p.parent / 'gfx803-native-rfc-series.json'
        self.manifest.write_text(json.dumps({'linux': {'reference': 'fixture', 'patches': ['one.patch', 'two.patch']}}))
        for name, old, new in [('one.patch', 'old', 'middle'), ('two.patch', 'middle', 'new')]:
            (p / name).write_text('diff --git a/a.c b/a.c\n--- a/a.c\n+++ b/a.c\n@@ -1,3 +1,3 @@\n before\n-' + old + '\n+' + new + '\n after\n')
        self.addCleanup(patch.stopall)
        patch.object(stage, 'ROOT', self.root).start()
        patch.object(stage, 'MANIFEST', self.manifest).start()
        self.out = self.root / 'out'

    def test_full_tree_order_and_receipt(self):
        r = stage.stage('linux', self.source, self.out, full_tree=True)
        self.assertEqual((self.out / 'a.c').read_text(), 'before\nnew\nafter\n')
        self.assertEqual((self.source / 'a.c').read_text(), 'before\nold\nafter\n')
        self.assertTrue((self.out / 'Makefile').is_file())
        self.assertFalse((self.out / '.git').exists())
        self.assertEqual(r, json.loads((self.out / 'gfx803-rfc-stage-receipt.json').read_text()))
        self.assertEqual(r['manifest_sha256'], hashlib.sha256(self.manifest.read_bytes()).hexdigest())
        self.assertEqual(len(r['patches']), 2)
        self.assertFalse(r['physical_retirement_certified'])
        self.assertFalse(r['build_pass'])

    def test_drm_only_is_separate_and_nonadmitting(self):
        m = json.loads(self.manifest.read_text())
        m["linux"]["patches"] = ["not-present.patch"]
        m["linux"]["drm_qualification_patches"] = ["one.patch", "two.patch"]
        self.manifest.write_text(json.dumps(m))
        with self.assertRaises(ValueError):
            stage.stage("linux", self.source, self.out,
                        qualification=True, drm_retirement=True)
        r = stage.stage("linux", self.source, self.out, drm_retirement=True)
        self.assertEqual(r["profile"], "drm-retirement-only")
        self.assertTrue(r["exact_context_replay"])
        self.assertEqual([p["exact_context_hunks"] for p in r["patches"]], [1, 1])
        self.assertEqual(r["patches"][-1]["exact_context_postimages"]["a.c"], r["output_sha256"]["a.c"])
        self.assertEqual((self.out / "a.c").read_text(), "before\nnew\nafter\n")
        self.assertFalse(r["deployment_authorized"])
        self.assertFalse(r["physical_retirement_certified"])

    def test_touched_only_remains_available(self):
        r = stage.stage('linux', self.source, self.out)
        self.assertFalse((self.out / 'Makefile').exists())
        self.assertFalse(r['full_tree'])

    def test_patch_failure_no_publication(self):
        (self.source / 'a.c').write_text('wrong\n')
        with self.assertRaises(subprocess.CalledProcessError):
            stage.stage('linux', self.source, self.out, full_tree=True)
        self.assertFalse(self.out.exists())
        self.assertEqual((self.source / 'a.c').read_text(), 'wrong\n')

    def test_refuse_source_subdirectory_and_existing_destination(self):
        with self.assertRaises(ValueError):
            stage.stage('linux', self.source, self.source / 'out', full_tree=True)
        self.out.mkdir()
        with self.assertRaises(ValueError):
            stage.stage('linux', self.source, self.out)

    def test_refuse_touched_symlink(self):
        (self.source / 'a.c').rename(self.root / 'external.c')
        (self.source / 'a.c').symlink_to(self.root / 'external.c')
        with self.assertRaises(ValueError):
            stage.stage('linux', self.source, self.out, full_tree=True)
        self.assertFalse(self.out.exists())
        self.assertEqual((self.root / 'external.c').read_text(), 'before\nold\nafter\n')

    def test_exact_context_ambiguity_refuses_qualification(self):
        m = json.loads(self.manifest.read_text())
        m["linux"]["drm_qualification_patches"] = ["one.patch"]
        self.manifest.write_text(json.dumps(m))
        f = self.source / "a.c"
        f.write_bytes(f.read_bytes() * 2)
        with self.assertRaisesRegex(ValueError, "2 exact preimages"):
            stage.stage("linux", self.source, self.out, drm_retirement=True)
        self.assertFalse(self.out.exists())

    def test_exact_context_missing_refuses_qualification(self):
        m = json.loads(self.manifest.read_text())
        m["linux"]["drm_qualification_patches"] = ["one.patch"]
        self.manifest.write_text(json.dumps(m))
        (self.source / "a.c").write_text("wrong\n")
        with self.assertRaisesRegex(ValueError, "0 exact preimages"):
            stage.stage("linux", self.source, self.out, drm_retirement=True)
        self.assertFalse(self.out.exists())



class DRMSeriesPatchGeometryTest(unittest.TestCase):
    def test_drm_series_disjoint_hunks_and_real_git_apply(self):
        """Synthetic preimages: catch invalid patch geometry, not donor drift."""
        import re

        manifest = json.loads(stage.MANIFEST.read_text())
        names = manifest["linux"]["drm_qualification_patches"]
        for name in names:
            with self.subTest(patch=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                candidate = stage.ROOT / "patches/linux" / name
                files = {}
                rel = None
                hunks = None
                for line in candidate.read_text().splitlines():
                    if line.startswith("--- a/"):
                        rel = line[6:]
                        if rel in files:
                            self.fail("duplicate file section: " + rel)
                        files[rel] = []
                        hunks = None
                    elif line.startswith("@@ "):
                        m = re.match(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
                        self.assertIsNotNone(m, line)
                        old, oc, new, nc = (int(m[1]), int(m[2] or 1),
                                            int(m[3]), int(m[4] or 1))
                        hunks = (old, oc, new, nc, [], [])
                        files[rel].append(hunks)
                    elif hunks is not None and line[:1] in (" ", "-", "+"):
                        if line[0] != "+":
                            hunks[4].append(line[1:])
                        if line[0] != "-":
                            hunks[5].append(line[1:])
                    elif line.startswith("diff --git "):
                        hunks = None

                self.assertTrue(files)
                expected = {}
                for rel, hunks in files.items():
                    pre = []
                    post = []
                    old_end = new_end = 0
                    delta = 0
                    for old, oc, new, nc, before, after in hunks:
                        self.assertEqual((len(before), len(after)), (oc, nc))
                        self.assertGreaterEqual(old - 1, old_end, rel)
                        self.assertGreaterEqual(new - 1, new_end, rel)
                        self.assertEqual(new - old, delta, rel)
                        gap = old - 1 - old_end
                        filler = [f"/* fixture {i} */" for i in range(old_end, old_end + gap)]
                        pre.extend(filler + before)
                        post.extend(filler + after)
                        old_end = old - 1 + oc
                        new_end = new - 1 + nc
                        delta += nc - oc
                    suffix = ["/* fixture tail */"]
                    file = root / rel
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_text("\n".join(pre + suffix) + "\n")
                    expected[rel] = "\n".join(post + suffix) + "\n"
                for flags in (["--check"], []):
                    subprocess.run(["git", "apply", *flags, str(candidate.resolve())],
                                   cwd=root, check=True, timeout=90)
                for rel, post in expected.items():
                    self.assertEqual((root / rel).read_text(), post, rel)



    def test_ttm_device_header_exact_eof(self):
        """Independent donor tail: #endif newline, no extra blank line."""
        candidate = stage.ROOT / "patches/linux/gfx803-ttm-retained-copy-discharge-candidate.patch"
        rel = "include/drm/ttm/ttm_device.h"
        section = candidate.read_text().split("diff --git a/" + rel + " b/" + rel + "\n", 1)[1]
        section = section.split("\ndiff --git ", 1)[0]
        hunk = "@@ " + section.split("@@ ")[-1]
        # The hunk header is relative to earlier hunks in the full patch.
        # Isolate it without changing its old-side context.
        hunk = hunk.replace("+302,9", "+300,9", 1)
        tail = (
            "\t\t    struct drm_vma_offset_manager *vma_manager,\n"
            "\t\t    unsigned int alloc_flags);\n"
            "void ttm_device_fini(struct ttm_device *bdev);\n"
            "void ttm_device_clear_dma_mappings(struct ttm_device *bdev);\n"
            "\n#endif\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            header = root / rel
            header.parent.mkdir(parents=True)
            prefix = "/* fixture */\n" * 299
            header.write_text(prefix + tail)
            isolated = root / "eof.patch"
            isolated.write_text(
                f"diff --git a/{rel} b/{rel}\n--- a/{rel}\n+++ b/{rel}\n"
                + hunk + "\n"
            )
            for flags in (["--check"], []):
                subprocess.run(["git", "apply", *flags, str(isolated)],
                               cwd=root, check=True, timeout=90)
            expected = tail.replace(
                "\n\n#endif\n",
                "\nbool ttm_device_owned_resv_pending(struct ttm_device *bdev);\n"
                "/* Live native parent, with terminal teardown excluded. */\n"
                "unsigned int ttm_device_retry_owned_resv(struct ttm_device *bdev);\n"
                "\n#endif\n",
            )
            self.assertEqual(header.read_text(), prefix + expected)


if __name__ == '__main__':
    unittest.main()
