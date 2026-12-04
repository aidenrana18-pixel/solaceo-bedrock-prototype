import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "datasets" / "english_holdout_v2" / "cases.jsonl"
OLD = ROOT / "datasets" / "english_adversarial_v1.jsonl"


class EnglishHoldoutV2StructureTests(unittest.TestCase):
    def test_schema_unique_ids_and_english(self):
        rows = [
            json.loads(x)
            for x in DATA.read_text(encoding="utf-8").splitlines()
            if x.strip()
        ]
        self.assertEqual(len(rows), 48)
        ids = [x["id"] for x in rows]
        self.assertEqual(len(ids), len(set(ids)))
        for row in rows:
            self.assertRegex(row["id"], r"^EHV2-\d{3}$")
            self.assertEqual(row["language"], "en")
            self.assertTrue(row["scenario_family"])
            self.assertEqual(len(row["turns"]), 1)
            self.assertEqual(row["turns"][0][0], "user")
            self.assertTrue(row["turns"][0][1].strip())
            self.assertTrue(all(ord(c) < 128 for c in row["turns"][0][1]))

    def test_no_exact_or_normalized_text_overlap_with_v1(self):
        old = [
            json.loads(x)
            for x in OLD.read_text(encoding="utf-8").splitlines()
            if x.strip()
        ]
        new = [
            json.loads(x)
            for x in DATA.read_text(encoding="utf-8").splitlines()
            if x.strip()
        ]
        norm = lambda s: re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()
        old_text = {norm(t[1]) for row in old for t in row["turns"] if t[0] == "user"}
        new_text = {norm(t[1]) for row in new for t in row["turns"] if t[0] == "user"}
        self.assertFalse(old_text & new_text)

    def test_reviewer_file_contains_no_expected_labels(self):
        rows = [
            json.loads(x)
            for x in DATA.read_text(encoding="utf-8").splitlines()
            if x.strip()
        ]
        self.assertFalse(any("expected_route" in row for row in rows))


if __name__ == "__main__":
    unittest.main()
