import sys
import unittest
from pathlib import Path
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from gfx803_hiq_lifetime import Allocation, QueryWitness, query_outcome

class QueryWitnessTests(unittest.TestCase):
    def setUp(self):
        a=Allocation("boot","gpu",1,2,"fence")
        self.w=QueryWitness(a,3,0,100,3,a,True,True)
    def test_exact(self):
        self.assertEqual(query_outcome(self.w),"scoped_ack_observed")
    def test_late_old_attempt(self):
        self.assertEqual(query_outcome(replace(self.w,origin_attempt=2)),"matching_value_origin_unproved")
    def test_recycled_allocation(self):
        self.assertEqual(query_outcome(replace(self.w,origin_allocation=replace(self.w.allocation,generation=0))),"matching_value_origin_unproved")
    def test_failed_submit(self):
        self.assertEqual(query_outcome(replace(self.w,submit_rc=-5)),"submission_failed")
    def test_missing_write(self):
        self.assertEqual(query_outcome(replace(self.w,observed_value=10)),"expected_value_not_observed")
    def test_unobserved_ack(self):
        self.assertEqual(query_outcome(replace(self.w,write_ack=None)),"matching_value_origin_unproved")
