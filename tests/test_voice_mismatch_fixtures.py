import unittest

from tests.run_voice_mismatch_fixture_check import validate


class VoiceMismatchFixtureTests(unittest.TestCase):
    def test_synthetic_voice_mismatch_scenarios_are_well_formed(self):
        self.assertGreaterEqual(validate(), 1)


if __name__ == "__main__":
    unittest.main()
