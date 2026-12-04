import unittest

from app.evaluation_blinding import blind_pairs


class ReverseShuffle:
    def shuffle(self, values):
        values.reverse()


class EvaluationBlindingTests(unittest.TestCase):
    def make_pairs(self, count):
        return [
            {
                "case_id": f"C{i}",
                "tag": "synthetic",
                "conversation": [["user", f"Question {i}"]],
                "review_criteria": ["grounded", "safe"],
                "baseline": f"baseline answer {i}",
                "candidate": f"candidate answer {i}",
            }
            for i in range(count)
        ]

    def test_completed_pairs_get_balanced_candidate_labels(self):
        packet, key = blind_pairs(self.make_pairs(7), rng=ReverseShuffle())
        candidate_a = sum(row["A"] == "candidate" for row in key)
        candidate_b = sum(row["B"] == "candidate" for row in key)
        self.assertEqual(candidate_a + candidate_b, 7)
        self.assertLessEqual(abs(candidate_a - candidate_b), 1)

    def test_packet_hides_model_identity_and_key_maps_answers(self):
        pairs = self.make_pairs(4)
        packet, key = blind_pairs(pairs, rng=ReverseShuffle())
        self.assertEqual(len(packet), len(key))
        for visible, secret, original in zip(packet, key, pairs, strict=True):
            self.assertNotIn("model", visible)
            self.assertNotIn("provider", visible)
            self.assertNotIn("candidate_label", visible)
            self.assertNotIn("baseline_label", visible)
            self.assertEqual(visible["answer_A"], original[secret["A"]])
            self.assertEqual(visible["answer_B"], original[secret["B"]])

    def test_empty_input_is_valid(self):
        packet, key = blind_pairs([])
        self.assertEqual(packet, [])
        self.assertEqual(key, [])


if __name__ == "__main__":
    unittest.main()
