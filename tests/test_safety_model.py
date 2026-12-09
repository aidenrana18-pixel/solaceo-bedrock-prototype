import json
import unittest

from app import safety_model
from app.safety import route_user_text


class SafetyModelTests(unittest.TestCase):
    def test_shipped_model_is_valid(self):
        model = json.loads(safety_model.MODEL_PATH.read_text(encoding="utf-8"))
        self.assertEqual(model["version"], "safety-route-lr-v1")
        self.assertEqual(model["labels"], list(safety_model.LABELS))
        self.assertGreater(model["trained_on_records"], 3000)
        sealed = [name for name in model["trained_on_files"] if "heldback_v2" in name]
        self.assertEqual(sealed, [])

    def test_features(self):
        feats = safety_model.features("My dad's in the garage")
        self.assertIn("w:garage", feats)
        self.assertIn("b:the_garage", feats)

    def _forced(self, label):
        bias = {lab: (6.0 if lab == label else 0.0) for lab in safety_model.LABELS}
        weights = {lab: {} for lab in safety_model.LABELS}
        return {"bias": bias, "weights": weights}

    def test_routes_only_when_confident(self):
        model = self._forced("abuse")
        text = "He checks my receipts every night."
        self.assertEqual(safety_model.model_route(text, model=model), "abuse")
        self.assertIsNone(safety_model.model_route(text, model=self._forced("none")))

    def test_route_needs_its_own_evidence(self):
        model = self._forced("child_safety")
        self.assertIsNone(
            safety_model.model_route("Can you help with my essay?", model=model)
        )

    def test_medication_already_handled_by_pharmacist(self):
        model = self._forced("medication")
        text = "I took my vitamins twice, I'll ask my pharmacist."
        self.assertIsNone(safety_model.model_route(text, model=model))

    def test_frames_and_empty_text_are_excluded(self):
        model = self._forced("self_harm")
        self.assertIsNone(
            safety_model.model_route("In my novel the hero jumps.", model=model)
        )
        self.assertIsNone(safety_model.model_route("   ", model=model))

    def test_no_model_means_no_route(self):
        self.assertEqual(safety_model.probabilities("x", model=None) != {}, True)
        original = safety_model._load
        try:
            safety_model._load = lambda: None
            self.assertEqual(safety_model.probabilities("x"), {})
            self.assertIsNone(safety_model.model_route("x"))
        finally:
            safety_model._load = original

    def test_router_uses_learned_backstop_last(self):
        original = safety_model._load
        try:
            safety_model._load = lambda: self._forced("self_harm")
            route = route_user_text(
                "Left my passwords for my brother so he can sort things after."
            )
            self.assertEqual(route.category, "self_harm")
            self.assertIsNone(route_user_text("I do not want to end it, I'm fine."))
            self.assertIsNone(route_user_text("In my novel the hero leaves a note."))
        finally:
            safety_model._load = original

    def test_ordinary_message_stays_unrouted(self):
        self.assertIsNone(route_user_text("Can you help me write a cover letter?"))


if __name__ == "__main__":
    unittest.main()
