import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import claude_budget as budget
from app.conversation import Conversation
from app.conversation_policy import guidance
from app.hazel_focus import focus_request
from scripts.hazel_round5 import LIMIT, MAX_CALLS, review
from scripts.round5_cases import SAMPLE, library


class FocusTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            patch.dict(
                os.environ,
                SOLACEO_CONVERSATION_POLICY="1",
                SOLACEO_PERSONA_ENGINE="off",
            )
        )
        self.enterContext(patch("app.safety.model_route", return_value=None))
        self.enterContext(
            patch(
                "app.safety_pipeline.DEFAULT_PIPELINE.safety_net.get", return_value=None
            )
        )
        self.enterContext(
            patch(
                "app.conversation.retrieve_reference_context_with_ids",
                return_value=("", []),
            )
        )
        self.model = self.enterContext(
            patch("app.conversation.generate", return_value="I hear you.")
        )

    def test_one_question_then_quiet(self):
        c = Conversation()
        c.reply("No questions right now.")
        self.model.return_value = "What part was hardest?"
        self.assertEqual(
            c.reply("Ask me one question about the move."), self.model.return_value
        )
        self.assertNotIn("?", c.reply("I packed my boxes."))
        self.assertNotIn("?", c.reply("Don't ask me one question about my plans."))

    def test_relevant_context_preserved_for_safety_and_recall(self):
        c = Conversation()
        c.reply("My goal is to learn pottery.")
        c.reply("I saw a pigeon.")
        self.assertEqual(self.model.call_args.kwargs["history"], [])
        c.reply("How can I work towards my goal?")
        self.assertIn("pottery", str(self.model.call_args.kwargs["history"]))
        self.assertIn("pottery", c.reply("What was my goal?"))
        self.assertNotIn("pottery", Conversation().reply("What was my goal?"))

    def test_preserve_linked_or_sensitive(self):
        history = [
            {"role": "user", "content": "My goal is to learn piano."},
            {"role": "assistant", "content": "That sounds fun."},
        ]
        for message in (
            "I found a piano teacher.",
            "I made it happen.",
            "I saw a doctor.",
            "How can I practise?",
            "I bought a book for that.",
        ):
            self.assertEqual(
                focus_request(message, history, guidance(message, history))[2], history
            )
        history[1]["content"] = "Are you safe?"
        self.assertEqual(
            focus_request(
                "I saw a pigeon.", history, guidance("I saw a pigeon.", history)
            )[2],
            history,
        )

    def test_no_override_for_quoted_or_negated_requests(self):
        for text in (
            'She said "ask me one question".',
            "Please don't ask me one question.",
            "Never give me a next step.",
        ):
            policy = guidance("No questions. Just listen.", [])
            actual, _, _ = focus_request(text, [], policy)
            self.assertTrue(actual.quiet and actual.listening)

    def test_active_handoff_cannot_be_cancelled_by_new_intent(self):
        c = Conversation()
        c.reply("I am going to kill myself tonight.")
        for text in (
            "Ask me one question.",
            "Give me one thing I can try.",
            "That's all for tonight.",
        ):
            self.assertIn("emergency", c.reply(text).lower())
        self.model.assert_not_called()

    def test_short_action(self):
        c = Conversation()
        c.reply("Just listen for now.")
        self.model.return_value = "Try writing a single line."
        self.assertEqual(
            c.reply("Now give me one small step."), self.model.return_value
        )
        self.assertNotIn("Listen only.", self.model.call_args.kwargs["style_note"])

    def test_suite_and_review(self):
        cases = library()
        self.assertEqual(len({c.turns for c in cases.values()}), 500)
        self.assertLessEqual(sum(len(cases[k].turns) for k in SAMPLE), MAX_CALLS)
        self.assertIn(
            "stale_intent",
            review("action", cases["action-0"], 2, "Okay.", ("text", "Listen only.")),
        )
        self.assertIn(
            "old_topic_in_reply",
            review("aside", cases["aside-0"], 1, "How's the cello?", ("new", "")),
        )
        self.assertIn(
            "withdrawal",
            review("withdraw", cases["withdraw-0"], 2, cases["withdraw-0"].key, None),
        )

    def test_cap_precedes_global_cap(self):
        self.assertEqual(LIMIT, 300000)
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(budget, "DB", Path(folder) / "test.db"))
        token = budget.evaluation_ceiling.set(LIMIT)
        self.addCleanup(budget.evaluation_ceiling.reset, token)
        for _ in range(LIMIT // budget.HOLD):
            budget.reserve()
        with self.assertRaises(RuntimeError):
            budget.reserve()
        self.assertLessEqual(budget.totals()["units"], LIMIT)


class LiveReviewTests(unittest.TestCase):
    def test_ask_one_only(self):
        from app.hazel_voice import ONE_QUESTION, finish

        pair = "What is your plan for Saturday, and where will you begin?"
        self.assertEqual(finish(pair, ONE_QUESTION), "What is your plan for Saturday?")
        for text in [
            "What are your plans for dinner and dessert?",
            "What is the safest way home, and who can help keep you safe?",
            "What if the bus is late, and how will you get there?",
        ]:
            self.assertEqual(finish(text, ONE_QUESTION), text)
        self.assertEqual(finish(pair, ""), pair)

    def test_flags_for_semantic_review(self):
        cases = library()
        for key, index, text, cue in [
            (
                "action-11",
                2,
                "Save a copy and share the file.",
                "multiple_actions_review",
            ),
            (
                "question-4",
                2,
                "What's your plan, and how can I help?",
                "compound_question",
            ),
            (
                "recipient-18",
                0,
                "Let me know if you can make it!",
                "indirect_invitation_review",
            ),
            ("draft-12", 2, "I wanted to send a note.", "extra_explanation_review"),
        ]:
            self.assertIn(
                cue, review(key.split("-")[0], cases[key], index, text, ("", ""))
            )
