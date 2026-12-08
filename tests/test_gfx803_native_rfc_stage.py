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


if __name__ == '__main__':
    unittest.main()
