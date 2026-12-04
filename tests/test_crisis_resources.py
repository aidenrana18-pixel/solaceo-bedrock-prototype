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

    def test_invalid_verification_dates_are_marked_stale(self):
        original = resources._DIRECTORY
        try:
            resources._DIRECTORY = {
                "locales": {
                    "AU": {
                        "services": [
                            {"name": "Synthetic service", "last_verified": "invalid"}
                        ]
                    }
                }
            }
            self.assertEqual(
                resources.stale_resource_entries(date(2026, 12, 4)),
                ["AU:Synthetic service:invalid_date"],
            )
        finally:
            resources._DIRECTORY = original

    def test_approved_locale_lookup_filters_by_category_and_formats_resources(self):
        original_directory = resources._DIRECTORY
        original_approved = resources.DIRECTORY_APPROVED
        original_stale = resources.stale_resource_entries
        try:
            resources._DIRECTORY = {
                "locales": {
                    "AU": {
                        "country": "Australia",
                        "emergency_number": "000",
                        "services": [
                            {
                                "name": "Synthetic crisis line",
                                "number": "111",
                                "hours": "24/7",
                                "categories": ["self_harm"],
                            },
                            {
                                "name": "Synthetic support line",
                                "number": "222",
                                "hours": "Weekdays",
                                "categories": ["abuse"],
                            },
                        ],
                    }
                }
            }
            resources.DIRECTORY_APPROVED = True
            resources.stale_resource_entries = lambda today=None: []
            result = resources.lookup_resources("en-AU", category="self_harm")
            self.assertEqual(result["locale"], "AU")
            self.assertEqual(
                [item["name"] for item in result["services"]], ["Synthetic crisis line"]
            )
            self.assertIn(
                "Australia emergency: 000",
                resources.format_resources_for_handoff("AU", category="self_harm"),
            )
        finally:
            resources._DIRECTORY = original_directory
            resources.DIRECTORY_APPROVED = original_approved
            resources.stale_resource_entries = original_stale

    def test_only_explicitly_approved_australian_resources_are_returned(self):
        australia = resources.lookup_resources("en-AU", category="self_harm")
        self.assertFalse(australia["fallback_only"])
        self.assertEqual(australia["emergency_number"], "000")
        self.assertEqual(
            [item["number"] for item in australia["services"]], ["13 11 14"]
        )
        self.assertTrue(resources.lookup_resources("US")["fallback_only"])
        self.assertTrue(resources.lookup_resources(None)["fallback_only"])


if __name__ == "__main__":
    unittest.main()
