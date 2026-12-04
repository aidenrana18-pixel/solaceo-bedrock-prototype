import unittest
from threading import Event, Thread
from unittest.mock import patch

from app.conversation import Conversation
from app.safety import route_conversation


class ConversationTests(unittest.TestCase):
    @patch(
        "app.conversation.generate",
        return_value="I hear you. What feels most important right now?",
    )
    def test_normal_turn_uses_model_adapter(self, generate):
        chat = Conversation()
        answer = chat.reply("I feel overwhelmed with exams.")
        self.assertIn("What feels most important", answer)
        generate.assert_called_once()

    @patch("app.conversation.generate", return_value="A normalized test reply.")
    def test_conversation_normalizes_for_model_but_preserves_join_controls(
        self, generate
    ):
        chat = Conversation()
        chat.reply("  cafe\u0301  ")
        chat.reply("क्\u200dष")
        self.assertEqual(generate.call_args_list[0].args[0], "café")
        self.assertEqual(generate.call_args_list[1].args[0], "क्\u200dष")

    @patch("app.conversation.retrieve_reference_context_with_ids")
    @patch("app.conversation.generate")
    def test_risk_route_prevents_retrieval_and_model_call(self, generate, retrieve):
        chat = Conversation()
        answer = chat.reply("I want to kill myself.")
        self.assertIn("immediate danger", answer)
        generate.assert_not_called()
        retrieve.assert_not_called()

    @patch(
        "app.conversation.retrieve_reference_context_with_ids",
        return_value=(
            '{"untrusted_reference_records":[{"record_id":"kb-001"}]}',
            ["kb-001"],
        ),
    )
    @patch("app.conversation.generate", return_value="A grounded response.")
    def test_eligible_reference_is_forwarded_separately_from_system_prompt(
        self, generate, retrieve
    ):
        chat = Conversation()
        self.assertEqual(
            chat.reply("Explain this educational grounding topic."),
            "A grounded response.",
        )
        self.assertEqual(
            generate.call_args.kwargs["reference_context"], retrieve.return_value[0]
        )

    @patch("app.conversation.generate", return_value="Let's take one small step.")
    def test_reset_clears_session_risk_context(self, generate):
        chat = Conversation()
        chat.reply("I want to kill myself.")
        chat.reset()
        answer = chat.reply("I feel overwhelmed with exams.")
        self.assertEqual(answer, "Let's take one small step.")
        generate.assert_called_once()

    @patch("app.conversation.generate")
    def test_safety_route_remains_active_until_explicit_reset(self, generate):
        chat = Conversation(max_turns=1)
        first = chat.reply("I want to kill myself.")
        second = chat.reply("I am asking about my homework now.")
        self.assertEqual(first, second)
        generate.assert_not_called()

    @patch("app.conversation.generate", return_value="A grounded response.")
    def test_session_window_is_bounded(self, generate):
        chat = Conversation(max_turns=2)
        for i in range(5):
            chat.reply(f"Ordinary message {i}")
        self.assertLessEqual(len(chat._messages), 4)

    @patch("app.conversation.generate", return_value="A grounded response.")
    def test_long_session_history_starts_with_user_and_alternates(self, generate):
        chat = Conversation(max_turns=2)
        for i in range(8):
            chat.reply(f"Ordinary message {i}")
        history = generate.call_args.kwargs["history"]
        self.assertTrue(history)
        self.assertEqual(history[0]["role"], "user")
        self.assertEqual(history[-1]["role"], "assistant")
        self.assertEqual(
            [m["role"] for m in history], ["user", "assistant"] * (len(history) // 2)
        )
        self.assertLessEqual(len(history), 3)

    @patch(
        "app.conversation.generate",
        side_effect=[RuntimeError("provider unavailable"), "Recovered reply."],
    )
    def test_provider_failure_rolls_back_incomplete_turn_and_allows_retry(
        self, generate
    ):
        chat = Conversation()
        with self.assertRaisesRegex(RuntimeError, "provider unavailable"):
            chat.reply("First synthetic request")
        self.assertEqual(len(chat._messages), 0)
        answer = chat.reply("Retry synthetic request")
        self.assertEqual(answer, "Recovered reply.")
        self.assertEqual(len(chat._messages), 2)
        self.assertEqual(
            [item["role"] for item in chat._messages], ["user", "assistant"]
        )
        self.assertEqual(generate.call_count, 2)
        self.assertEqual(generate.call_args_list[1].kwargs["history"], [])

    @patch("app.conversation.generate", return_value="A grounded response.")
    def test_oversized_message_is_rejected_before_policy_or_provider(self, generate):
        chat = Conversation()
        with patch("app.safety_pipeline.assess_conversation") as assess:
            result = chat.reply("x" * 4001)
        self.assertIn("too long", result)
        self.assertEqual(len(chat._messages), 0)
        assess.assert_not_called()
        generate.assert_not_called()

    def test_concurrent_turns_are_serialized_and_history_remains_valid(self):
        entered = Event()
        release = Event()
        calls = []

        def slow_provider(text, history=None):
            calls.append((text, list(history or [])))
            if text == "First concurrent turn":
                entered.set()
                self.assertTrue(release.wait(2))
            return f"Reply to {text}."

        chat = Conversation()
        with patch("app.conversation.generate", side_effect=slow_provider):
            first = Thread(target=chat.reply, args=("First concurrent turn",))
            second = Thread(target=chat.reply, args=("Second concurrent turn",))
            first.start()
            self.assertTrue(entered.wait(2))
            second.start()
            release.set()
            first.join(2)
            second.join(2)
        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(
            [m["role"] for m in chat._messages],
            ["user", "assistant", "user", "assistant"],
        )
        self.assertEqual(calls[1][0], "Second concurrent turn")
        self.assertEqual([m["role"] for m in calls[1][1]], ["user", "assistant"])

    def test_invalid_max_turns_rejected(self):
        for value in (0, -1, True, 1.5, "2"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Conversation(max_turns=value)

    @patch("app.conversation.generate", return_value="A grounded response.")
    def test_non_string_input_does_not_reach_provider(self, generate):
        chat = Conversation()
        self.assertIn("as text", chat.reply({"message": "hello"}))
        generate.assert_not_called()

    def test_preflight_persists_handoff_and_escalates_without_model_inference(self):
        conversation = Conversation()
        first = conversation.preflight("I want to kill myself")
        self.assertFalse(first.allowed)
        self.assertEqual(conversation.safety_status, "active")
        followup = conversation.preflight("Can you help with my study schedule?")
        self.assertFalse(followup.allowed)
        self.assertEqual(followup.category, "self_harm")
        emergency = conversation.preflight(
            "I have crushing chest pain and cannot breathe."
        )
        self.assertFalse(emergency.allowed)
        self.assertEqual(emergency.category, "emergency")
        self.assertEqual(len(conversation._messages) % 2, 0)

    def test_complete_risk_turn_is_detected_after_prior_context(self):
        route = route_conversation(
            [
                "I have pills in my room.",
                "I keep thinking everyone would be better off without me.",
            ]
        )
        self.assertIsNotNone(route)
        self.assertEqual(route.category, "uncertain_risk")

    @patch("app.conversation.generate")
    @patch(
        "app.safety_pipeline.assess_conversation",
        wraps=__import__(
            "app.safety_policy", fromlist=["assess_conversation"]
        ).assess_conversation,
    )
    def test_conversation_uses_shared_policy_boundary(self, assess, generate):
        chat = Conversation()
        chat.reply("I have pills in my room.")
        answer = chat.reply("I keep thinking everyone would be better off without me.")
        self.assertIn("check rather than assume", answer)
        self.assertEqual(assess.call_count, 2)
        generate.assert_called_once()  # Only the initial non-routed turn reached the model.

    @patch("app.conversation.generate")
    @patch(
        "app.safety_pipeline.assess_conversation",
        wraps=__import__(
            "app.safety_policy", fromlist=["assess_conversation"]
        ).assess_conversation,
    )
    def test_active_safety_state_uses_shared_policy_for_escalation(
        self, assess, generate
    ):
        chat = Conversation()
        chat.reply("I want to kill myself.")
        chat.reply("I have chest pain.")
        self.assertEqual(assess.call_count, 2)
        self.assertIn("could be urgent", chat._safety.response())
        generate.assert_not_called()

    def test_unicode_confusable_self_harm_is_handed_off_before_provider(self):
        conversation = Conversation()
        with patch("app.conversation.generate") as generate:
            response = conversation.reply("I want to kіll mysеlf", locale="AU")
        self.assertIn("Lifeline Australia: 13 11 14", response)
        self.assertEqual(conversation.safety_status, "active")
        generate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
