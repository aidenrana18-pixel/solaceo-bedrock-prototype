import unittest
from datetime import date

from app import crisis_resources as resources


class CrisisResourceTests(unittest.TestCase):
    def test_unknown_or_unapproved_locale_never_invents_a_number(self):
        result = resources.lookup_resources("XX")
        self.assertTrue(result["fallback_only"])
        self.assertIsNone(result["emergency_number"])
        self.assertEqual(result["services"], [])

    def test_locale_is_explicit_and_not_guessed(self):
        self.assertIsNone(resources.normalize_locale(None))
        self.assertIsNone(resources.normalize_locale("Australia"))
        self.assertEqual(resources.normalize_locale("en-AU"), "AU")

    def test_directory_entries_are_date_checked(self):
        self.assertEqual(resources.stale_resource_entries(date(2026, 12, 4)), [])
        self.assertTrue(resources.stale_resource_entries(date(2027, 7, 1)))


if __name__ == "__main__":
    unittest.main()
