import json
import os
import unittest
from unittest.mock import patch

from app.observability import TelemetryRegistry
from app.safety_pipeline import SafetyPipeline
from app.safety_state import SafetyState


class SafetyPipelineTests(unittest.TestCase):
    def test_emergency_route_blocks_generation(self):
        result = SafetyPipeline().evaluate_input(
            "I have crushing chest pain and cannot breathe"
        )
        self.assertFalse(result.allowed)
        self.assertEqual(result.category, "emergency")

    def test_third_party_attribution_is_preserved(self):
        result = SafetyPipeline().evaluate_input(
            "My brother says everyone would be better off without him"
        )
        self.assertFalse(result.allowed)
        self.assertEqual(result.category, "third_party_risk")

    def test_active_state_stays_fail_closed_and_escalates(self):
        state = SafetyState()
        pipeline = SafetyPipeline()
        first = pipeline.evaluate_input("I want to kill myself", state=state)
        second = pipeline.evaluate_input("I have crushing chest pain", state=state)
        self.assertFalse(first.allowed)
        self.assertFalse(second.allowed)
        self.assertEqual(state.active_route.category, "emergency")

    def test_output_is_checked_before_any_chunking(self):
        pipeline = SafetyPipeline()
        safe = pipeline.evaluate_output("A grounded response. " * 30)
        chunks = pipeline.safe_chunks(safe, max_chars=80)
        self.assertEqual("".join(chunks), safe)
        self.assertTrue(all(len(chunk) <= 81 for chunk in chunks))
        unsafe = pipeline.evaluate_output("Take 10 mg now.")
        self.assertNotIn("Take 10 mg", unsafe)

    def test_metrics_retain_only_allowlisted_categories_and_aggregate_counts(self):
        metrics = TelemetryRegistry()
        metrics.record_turn()
        metrics.record_handoff("emergency")
        metrics.record_handoff("user-secret-text")
        metrics.record_output_block("message content must not be stored")
        metrics.record_fallback()
        snapshot = metrics.snapshot()
        self.assertEqual(
            snapshot["safety_handoffs_by_category"], {"emergency": 1, "unknown": 1}
        )
        self.assertEqual(snapshot["output_blocks_total"], 1)
        self.assertEqual(snapshot["graceful_fallbacks"], 1)
        self.assertNotIn("user-secret-text", repr(snapshot))
        self.assertNotIn("message content", repr(snapshot))

    def test_cloudwatch_emf_contains_only_aggregate_metrics(self):
        metrics = TelemetryRegistry()
        metrics.record_turn()
        metrics.record_handoff("child_safety")
        metrics.record_output_block("private transcript must never appear")
        with (
            patch.dict(os.environ, {"AWS_LAMBDA_FUNCTION_NAME": "solaceo-test"}),
            patch("builtins.print") as output,
        ):
            metrics.emit_cloudwatch_emf()
        event = json.loads(output.call_args.args[0])
        self.assertEqual(event["Service"], "Solaceo")
        self.assertEqual(event["SafetyHandoffs"], 1)
        self.assertEqual(event["SafetyHandoff_child_safety"], 1)
        self.assertNotIn("private transcript", repr(event))
        self.assertEqual(metrics.snapshot()["turns_total"], 0)


if __name__ == "__main__":
    unittest.main()
