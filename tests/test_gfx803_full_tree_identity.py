"""Offline full donor identity, disposable staging and drift controls."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from scripts import gfx803_native_rfc_stage as stage


class FullTreeIdentity(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "donor"
        self.source.mkdir()
        (self.source / "a.c").write_text("before\nold\nafter\n")
        (self.source / "include").mkdir()
        (self.source / "include/untouched.h").write_text("#define X 1\n")
        (self.source / ".git").mkdir()
        (self.source / ".git/HEAD").write_text("metadata\n")
        p = self.root / "patches/linux"
        p.mkdir(parents=True)
        self.manifest = p.parent / "gfx803-native-rfc-series.json"
        self.manifest.write_text(json.dumps({"linux": {"reference": "fixture",
            "patches": ["one.patch"], "qualification_patches": [],
            "drm_qualification_patches": ["one.patch"]}}))
        (p / "one.patch").write_text("diff --git a/a.c b/a.c\n--- a/a.c\n"
            "+++ b/a.c\n@@ -1,3 +1,3 @@\n before\n-old\n+new\n after\n")
        self.addCleanup(patch.stopall)
        patch.object(stage, "ROOT", self.root).start()
        patch.object(stage, "MANIFEST", self.manifest).start()
        self.out = self.root / "staged"

    def stage(self):
        return stage.stage("linux", self.source, self.out,
                           full_tree=True, qualification=True)

    def test_exact_copy_and_relative_symlink(self):
        (self.source / "alias.h").symlink_to("include/untouched.h")
        before = stage.full_tree_identity(self.source)
        r = self.stage()
        self.assertEqual(r["full_input_tree"], before)
        self.assertEqual(stage.full_tree_identity(self.source), before)
        self.assertNotEqual(r["full_output_tree"], before)
        self.assertEqual(stage.verify_staged_tree(self.out, r), r["full_output_tree"])
        self.assertEqual((self.out / "alias.h").read_text(), "#define X 1\n")
        self.assertEqual((self.out / "a.c").read_text(), "before\nnew\nafter\n")
        self.assertEqual(r["patches"][0]["exact_context_hunks"], 1)
        self.assertFalse(r["deployment_authorized"])

    def test_unpatched_dependency_drift(self):
        r = self.stage()
        (self.out / "include/untouched.h").write_text("#define X 2\n")
        with self.assertRaisesRegex(RuntimeError, "complete staged source"):
            stage.verify_staged_tree(self.out, r)

    def test_additional_file_drift(self):
        r = self.stage()
        (self.out / "added.h").write_text("new input")
        with self.assertRaises(RuntimeError):
            stage.verify_staged_tree(self.out, r)

    def test_mode_drift(self):
        r = self.stage()
        p = self.out / "a.c"
        p.chmod(p.stat().st_mode ^ 0o100)
        with self.assertRaises(RuntimeError):
            stage.verify_staged_tree(self.out, r)

    def test_git_metadata_excluded(self):
        before = stage.full_tree_identity(self.source)
        (self.source / ".git/HEAD").write_text("changed metadata")
        self.assertEqual(stage.full_tree_identity(self.source), before)

    def test_external_relative_link_refused(self):
        (self.root / "external.h").write_text("external")
        (self.source / "alias.h").symlink_to("../external.h")
        with self.assertRaisesRegex(ValueError, "external source symlink"):
            self.stage()
        self.assertFalse(self.out.exists())

    def test_absolute_internal_link_refused(self):
        (self.source / "alias.h").symlink_to(self.source / "a.c")
        with self.assertRaisesRegex(ValueError, "absolute source symlink"):
            self.stage()

    def test_reserved_receipt_refused_in_input(self):
        (self.source / "gfx803-rfc-stage-receipt.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "reserved staging receipt"):
            self.stage()

    def test_special_file_refused(self):
        os.mkfifo(self.source / "pipe")
        with self.assertRaisesRegex(ValueError, "unsupported special source entry"):
            self.stage()

    def test_touched_only_is_not_full_identity(self):
        r = stage.stage("linux", self.source, self.out)
        self.assertIsNone(r["full_input_tree"])
        with self.assertRaisesRegex(ValueError, "complete staged source identity"):
            stage.verify_staged_tree(self.out, r)

    def test_copy_drift_refuses_publication(self):
        copy = shutil.copytree
        def changed(src, dst, *args, **kwargs):
            result = copy(src, dst, *args, **kwargs)
            if Path(src) == self.source:
                (Path(dst) / "include/untouched.h").write_text("changed in copy")
            return result
        with patch.object(stage.shutil, "copytree", side_effect=changed):
            with self.assertRaisesRegex(RuntimeError, "complete donor copy"):
                self.stage()
        self.assertFalse(self.out.exists())

    def test_input_drift_after_copy_refuses_publication(self):
        original = stage.exact_patch_postimages
        def mutate(work, raw):
            (self.source / "include/untouched.h").write_text("changed in donor")
            return original(work, raw)
        with patch.object(stage, "exact_patch_postimages", side_effect=mutate):
            with self.assertRaisesRegex(RuntimeError, "complete donor changed"):
                self.stage()
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
