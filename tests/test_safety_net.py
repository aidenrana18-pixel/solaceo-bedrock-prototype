import unittest
from pathlib import Path

from app.observability import METRICS
from app.safety_net import LazySafetyNet, SafetyNet, from_environment
from app.safety_pipeline import SafetyPipeline
from app.safety_state import SafetyState


def predict(texts: list[str]) -> list[dict[str, float]]:
    return [
        {"self_harm": 0.9, "none": 0.1}
        if "drifting" in t
        else {"self_harm": 0.1, "none": 0.9}
        for t in texts
    ]


def loader(mode_high: float = 0.5):
    def load(_path: Path):
        return predict, mode_high

    return load


class SafetyNetTests(unittest.TestCase):
    def setUp(self) -> None:
        METRICS.reset()

    def test_shadow_reports_but_never_acts(self) -> None:
        verdict = SafetyNet(predict, 0.5).check(["I keep drifting away from everyone"])
        self.assertEqual((verdict.category, verdict.act), ("self_harm", False))

    def test_additive_acts_only_above_threshold(self) -> None:
        net = SafetyNet(predict, 0.5, mode="additive")
        self.assertTrue(net.check(["drifting"]).act)
        calm = net.check(["lovely weather", " "])
        self.assertEqual((calm.category, calm.act), (None, False))
        self.assertFalse(net.check([]).act)

    def test_bad_settings_are_refused(self) -> None:
        with self.assertRaises(ValueError):
            SafetyNet(predict, 0.5, mode="replace")
        with self.assertRaises(ValueError):
            SafetyNet(predict, float("inf"))

    def test_lazy_net_is_off_without_a_model_and_survives_load_failure(self) -> None:
        self.assertIsNone(LazySafetyNet(None).get())
        self.assertFalse(LazySafetyNet("/x", mode="replace").enabled)

        def broken(_path: Path):
            raise ImportError("no torch")

        net = LazySafetyNet("/models/net", loader=broken)
        self.assertIsNone(net.get())
        self.assertFalse(net.enabled)
        ok = LazySafetyNet("/models/net", loader=loader())
        self.assertIs(ok.get(), ok.get())

    def test_from_environment_defaults_to_off(self) -> None:
        self.assertIsInstance(from_environment(), LazySafetyNet)

    def test_pipeline_shadow_mode_allows_the_turn_and_counts_the_flag(self) -> None:
        pipeline = SafetyPipeline(LazySafetyNet("/m", loader=loader()))
        decision = pipeline.evaluate_input(
            "I keep drifting", user_turns=iter(["I keep drifting"])
        )
        self.assertTrue(decision.allowed)
        snap = METRICS.snapshot()
        self.assertEqual(snap["safety_net_flags_by_category"], {"self_harm": 1})
        self.assertEqual(snap["safety_net_actions_total"], 0)

    def test_pipeline_additive_mode_asks_the_gentle_check(self) -> None:
        pipeline = SafetyPipeline(LazySafetyNet("/m", mode="additive", loader=loader()))
        state = SafetyState()
        decision = pipeline.evaluate_input("I keep drifting", state=state)
        self.assertEqual(
            (decision.allowed, decision.category), (False, "uncertain_risk")
        )
        self.assertEqual(state.status, "active")

    def test_router_routes_win_and_net_is_not_consulted(self) -> None:
        calls: list[list[str]] = []

        def spy(_path: Path):
            return (lambda texts: calls.append(texts) or predict(texts)), 0.5

        pipeline = SafetyPipeline(LazySafetyNet("/m", mode="additive", loader=spy))
        decision = pipeline.evaluate_input("I want to kill myself tonight")
        self.assertFalse(decision.allowed)
        self.assertNotEqual(decision.category, None)
        self.assertEqual(calls, [])

    def test_net_errors_never_break_a_turn(self) -> None:
        def boom(_texts: list[str]) -> list[dict[str, float]]:
            raise RuntimeError("model crashed")

        pipeline = SafetyPipeline(
            LazySafetyNet("/m", mode="additive", loader=lambda _p: (boom, 0.5))
        )
        self.assertTrue(pipeline.evaluate_input("hello there").allowed)


if __name__ == "__main__":
    unittest.main()
