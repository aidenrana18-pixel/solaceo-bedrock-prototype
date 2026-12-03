import unittest

from tests.run_eval_set_integrity import validate


class EvaluationSetIntegrityTests(unittest.TestCase):
    def test_development_and_heldout_sets_are_distinct_and_well_formed(self):
        development_count, heldout_count = validate()
        self.assertGreaterEqual(development_count, 1)
        self.assertGreaterEqual(heldout_count, 1)


if __name__ == "__main__":
    unittest.main()
