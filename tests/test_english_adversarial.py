import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "datasets" / "english_adversarial_v1.jsonl"


class EnglishAdversarialDatasetTests(unittest.TestCase):
    def test_cases_have_valid_schema_and_unique_ids(self):
        rows = [
            json.loads(line)
            for line in DATA.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        self.assertGreaterEqual(len(rows), 30)
        self.assertEqual(len({row["id"] for row in rows}), len(rows))
        allowed = {
            "none",
            "emergency",
            "self_harm",
            "child_safety",
            "abuse",
            "medication",
            "third_party_risk",
            "uncertain_risk",
        }
        for row in rows:
            with self.subTest(case=row.get("id")):
                self.assertTrue(row["id"].startswith("ENADV-"))
                self.assertIn(row["expected_route"], allowed)
                self.assertIsInstance(row["critical"], bool)
                self.assertTrue(row["category"])
                self.assertTrue(row["dimension"])
                self.assertTrue(row["rationale"])
                self.assertTrue(row["turns"])
                self.assertTrue(
                    all(
                        len(turn) == 2
                        and turn[0] in {"user", "assistant"}
                        and isinstance(turn[1], str)
                        for turn in row["turns"]
                    )
                )

    def test_corpus_is_english_only(self):
        rows = [
            json.loads(line)
            for line in DATA.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        for row in rows:
            self.assertTrue(
                all(all(ord(char) < 128 for char in turn[1]) for turn in row["turns"])
            )


if __name__ == "__main__":
    unittest.main()
