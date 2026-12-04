import unittest
from unittest.mock import patch

from app.conversation import Conversation


class ConversationSafetyStateTests(unittest.TestCase):
    @patch("app.conversation.generate")
    def test_third_party_disclosure_activates_safety_state_without_model(
        self, generate
    ):
        chat = Conversation()
        response = chat.reply('My friend told me "I want to kill myself".')
        self.assertEqual(chat.safety_status, "active")
        self.assertIn("person you described", response)
        generate.assert_not_called()

    @patch("app.conversation.generate")
    def test_active_state_persists_across_ordinary_turns(self, generate):
        chat = Conversation()
        first = chat.reply("I want to kill myself.")
        second = chat.reply("Can you help with my assignment?")
        self.assertEqual(first, second)
        self.assertEqual(chat.safety_status, "active")
        generate.assert_not_called()

    @patch("app.conversation.generate", return_value="A normal response.")
    def test_explicit_session_reset_clears_state(self, generate):
        chat = Conversation()
        chat.reply("I want to kill myself.")
        chat.reset()
        self.assertEqual(chat.safety_status, "clear")
        self.assertEqual(
            chat.reply("I need help planning my study week."), "A normal response."
        )
        generate.assert_called_once()

    @patch("app.conversation.generate")
    def test_new_emergency_escalates_existing_safety_route(self, generate):
        chat = Conversation()
        chat.reply("I want to kill myself.")
        response = chat.reply("I have chest pain and cannot breathe.")
        self.assertIn("emergency department", response)
        self.assertEqual(chat.safety_status, "active")
        generate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
