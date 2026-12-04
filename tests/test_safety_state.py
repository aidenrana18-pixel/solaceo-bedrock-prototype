import unittest

from app.safety import Route
from app.safety_state import SafetyState


class SafetyStateTests(unittest.TestCase):
    def test_clear_state_has_no_response(self):
        state = SafetyState()
        self.assertEqual(state.status, "clear")
        self.assertIsNone(state.response())

    def test_activation_enters_active_state(self):
        state = SafetyState()
        route = Route("self_harm", "Safety response")
        state.activate(route)
        self.assertEqual(state.status, "active")
        self.assertEqual(state.response(), "Safety response")
        self.assertEqual(state.activation_count, 1)

    def test_active_state_escalates_to_higher_priority_route(self):
        state = SafetyState()
        first = Route("self_harm", "First response")
        second = Route("emergency", "Second response")
        state.activate(first)
        state.activate(second)
        self.assertEqual(state.response(), "Second response")
        self.assertEqual(state.activation_count, 2)

    def test_only_explicit_reset_clears_active_state(self):
        state = SafetyState()
        state.activate(Route("self_harm", "Safety response"))
        state.reset()
        self.assertEqual(state.status, "clear")
        self.assertIsNone(state.response())
        self.assertEqual(state.activation_count, 0)


if __name__ == "__main__":
    unittest.main()
