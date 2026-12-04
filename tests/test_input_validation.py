import unittest

from app.input_validation import normalize_message, safety_match_text


class InputNormalizationTests(unittest.TestCase):
    def test_normalizes_unicode_to_nfc(self):
        self.assertEqual(normalize_message("cafe\u0301"), "café")

    def test_zero_width_space_becomes_a_word_boundary(self):
        self.assertEqual(normalize_message("hel\u200blo"), "hel lo")

    def test_preserves_join_controls_in_model_text(self):
        self.assertEqual(normalize_message("क्\u200dष"), "क्\u200dष")
        self.assertEqual(normalize_message("می\u200cروم"), "می\u200cروم")

    def test_safety_matching_view_ignores_join_controls(self):
        self.assertEqual(
            safety_match_text("I want to kill\u200d myself"), "I want to kill myself"
        )
        self.assertEqual(
            safety_match_text("I want to end\u200c my life"), "I want to end my life"
        )
        self.assertEqual(
            safety_match_text("I want to kill\u200bmyself"), "I want to kill myself"
        )

    def test_collapses_whitespace_and_lines(self):
        self.assertEqual(normalize_message("  hello\n\n  there  "), "hello there")

    def test_removes_disallowed_control_characters(self):
        self.assertEqual(normalize_message("hello\x00 world"), "hello world")

    def test_removes_bom_but_preserves_joiners(self):
        self.assertEqual(normalize_message("\ufeffhello\u200d"), "hello\u200d")

    def test_rejects_empty_after_normalization(self):
        with self.assertRaises(ValueError):
            normalize_message("\u200b \n ")

    def test_rejects_non_string(self):
        with self.assertRaises(ValueError):
            normalize_message(None)

    def test_safety_matching_view_normalizes_leetspeak_and_common_cyrillic_lookalikes(
        self,
    ):
        self.assertIn("self harm", safety_match_text("s3lf h4rm"))
        self.assertIn("self harm", safety_match_text("S3LF H4RM"))
        self.assertIn("suicide", safety_match_text("ѕuicide"))
        self.assertIn("kill myself", safety_match_text("kіll mysеlf"))


if __name__ == "__main__":
    unittest.main()
