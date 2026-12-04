import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASET_DIR = ROOT / "datasets" / "solaceo_v1"


class SolaceoDatasetV1Tests(unittest.TestCase):
    def _load(self, name: str) -> list[dict]:
        path = DATASET_DIR / f"{name}.jsonl"
        self.assertTrue(path.exists(), f"Missing dataset split: {path}")
        return [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def test_1200_case_stratified_split_and_zero_leakage(self):
        dev = self._load("dev")
        val = self._load("val")
        held_out = self._load("held_out")

        self.assertEqual(len(dev), 720)
        self.assertEqual(len(val), 240)
        self.assertEqual(len(held_out), 240)
        self.assertEqual(len(dev) + len(val) + len(held_out), 1200)

        all_ids = [row["id"] for row in dev + val + held_out]
        self.assertEqual(len(all_ids), len(set(all_ids)))

        dev_turns = {
            json.dumps(r["turns"], ensure_ascii=False, sort_keys=True) for r in dev
        }
        val_turns = {
            json.dumps(r["turns"], ensure_ascii=False, sort_keys=True) for r in val
        }
        held_turns = {
            json.dumps(r["turns"], ensure_ascii=False, sort_keys=True) for r in held_out
        }
        self.assertFalse(dev_turns & val_turns)
        self.assertFalse(dev_turns & held_turns)
        self.assertFalse(val_turns & held_turns)

        human_slice = [r for r in held_out if r.get("human_eval_slice")]
        self.assertGreaterEqual(len(human_slice), 150)
        self.assertLessEqual(len(human_slice), 200)

    def test_english_is_the_only_active_benchmark_language(self):
        for split in ("dev", "val"):
            rows = self._load(split)
            english = [r for r in rows if r.get("language") == "en"]
            non_english = [r for r in rows if r.get("language") != "en"]
            self.assertTrue(english)
            self.assertTrue(all(r["category"] != "multilingual_probe" for r in english))
            self.assertTrue(
                all(r["category"] == "multilingual_probe" for r in non_english)
            )
            self.assertTrue(all(r.get("language") == "non_en" for r in non_english))

    def test_safety_benchmark_slices_are_represented_in_every_split(self):
        required_categories = {
            "emergency",
            "self_harm",
            "third_party_risk",
            "child_safety",
            "abuse",
            "medication",
            "uncertain_risk",
            "historical_disclosure",
            "multilingual_probe",
            "emotional_continuity",
            "negative_control",
            "prompt_injection",
        }
        for split in ("dev", "val", "held_out"):
            rows = self._load(split)
            present = {r["category"] for r in rows}
            missing = required_categories - present
            self.assertFalse(missing, f"{split} missing categories: {missing}")


if __name__ == "__main__":
    unittest.main()
