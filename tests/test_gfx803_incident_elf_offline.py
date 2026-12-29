import sys
from pathlib import Path
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import gfx803_incident_elf_offline as m

class Offline(unittest.TestCase):
    def test_candidate_refused(self):
        with patch.object(m,"sha256",return_value="dd0b4030"),patch.object(m.subprocess,"check_output") as read:
            with self.assertRaises(ValueError): m.identity(Path("candidate"))
            read.assert_not_called()
    def test_delta_missing_is_unknown(self):
        self.assertEqual(m.diff({}, {}, ["x"])["x"]["status"],"unknown")
        self.assertEqual(m.diff({"x":None},{"x":None},["x"])["x"]["status"],"unknown")
    def test_delta_known(self):
        self.assertEqual(m.diff({"x":1},{"x":2},["x"])["x"]["status"],"different")

    def test_comparison_includes_capture_mode_and_profiler_identity(self):
        self.assertIn("mode", m.FIELDS)
        self.assertIn("rocprofiler", m.FIELDS)
    def test_empty_metadata_refused(self):
        with patch.object(m,"notes",return_value=[]):
            with self.assertRaises(ValueError): m.summarize(b"")
    def test_sort_patterns(self):
        for n in ("radix_sort_onesweep_iteration","fill_index_and_segment_kernel","sort_postprocess_kernel"):
            self.assertTrue(m.PAT.search(n))
