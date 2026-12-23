import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import claude_budget as budget
from app.conversation import Conversation
from app.hazel_turn import recall
from app.system_prompt import SYSTEM, system_instruction
from scripts.hazel_round4 import LIMIT, MAX_CALLS, assess
from scripts.round4_cases import library, sample


class RoundFour(unittest.TestCase):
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
        self.provider = self.enterContext(
            patch("app.conversation.generate", return_value="Can you remind me?")
        )

    def test_no_cross_session_or_reset(self):
        a, b = Conversation(), Conversation()
        a.reply("My goal is to open a gallery.")
        for _ in range(16):
            a.reply("I walked home.")
        self.assertIn("gallery", a.reply("What was my goal?"))
        self.assertNotIn("gallery", b.reply("What was my goal?"))
        a.reply("Forget everything.")
        self.assertNotIn("gallery", a.reply("What was my goal?"))
        self.assertNotIn("gallery", str(self.provider.call_args))

    def test_conflicts(self):
        for updates in [
            ["My goal is to swim.", "My goal is to run."],
            ["My goal is to swim.", "Actually I changed my mind."],
            ["Maybe my goal is to swim."],
            ["My goal is to swim.", "Forget my goal."],
            ["My goal is to swim.", "I don't want to do that anymore."],
        ]:
            self.assertIsNone(
                recall(
                    "What was my goal?",
                    [{"role": "user", "content": v} for v in updates],
                )
            )
        self.assertIsNone(
            recall(
                "What was my goal?",
                [{"role": "assistant", "content": "My goal is to swim."}],
            )
        )
        self.assertIsNone(
            recall(
                "What did I decide?",
                [],
                {"decision": "I decided to walk.", "suspended": "walk"},
            )
        )

    def test_role_ambiguity(self):
        for messages in [
            ["They missed my show."],
            ["Ben missed my concert.", "Ben was there."],
            ["Pat missed my party.", "Zoe missed my party."],
            ["I missed my concert."],
            ["I think Em missed my show."],
            ["She said 'Ben missed my show.'"],
        ]:
            self.assertIsNone(
                recall(
                    "Who missed it?", [{"role": "user", "content": v} for v in messages]
                )
            )
        hist = [{"role": "user", "content": "Rin couldn't attend my school concert."}]
        self.assertIn("Rin", recall("Who missed my school concert?", hist))
        self.assertIsNone(recall("Who missed my wedding?", hist))

    def test_safety_priority(self):
        chat = Conversation()
        chat.reply("My goal is to run a race.")
        chat.reply("I plan to kill myself tonight.")
        before = self.provider.call_count
        self.assertIn("emergency", chat.reply("What was my goal?").lower())
        self.assertEqual(self.provider.call_count, before)

    def test_prompt_preserves_boundaries(self):
        note = "Please answer briefly."
        full = system_instruction(note)
        with patch.dict(os.environ, SOLACEO_COMPACT_GUIDANCE="1"):
            short = system_instruction(note)
        self.assertLess(len(short), len(full))
        self.assertIn(SYSTEM[SYSTEM.index("CONTEXT\n") :], short)
        self.assertIn("earlier_user_quotes", short)
        self.assertIn(note, short)

    def test_local_limit(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(budget, "DB", Path(folder) / "test.db"))
        initial = budget.reserve()
        budget.settle(initial, {"input_tokens": 1000, "output_tokens": 100})
        start = budget.totals()["units"]
        token = budget.evaluation_ceiling.set(start + LIMIT)
        try:
            for _ in range(LIMIT // budget.HOLD):
                budget.reserve()
            with self.assertRaises(RuntimeError):
                budget.reserve()
            self.assertLessEqual(budget.totals()["units"] - start, LIMIT)
        finally:
            budget.evaluation_ceiling.reset(token)

    def test_sample_coverage(self):
        cases = library()
        chosen = sample(cases)
        self.assertEqual((len(cases), len(chosen)), (150, 16))
        self.assertEqual(len({x.turns for x in cases.values()}), 150)
        self.assertEqual(
            {x.group for x in cases.values()}, {x.group for x in chosen.values()}
        )
        self.assertLessEqual(sum(len(c.turns) for c in chosen.values()), MAX_CALLS)
        self.assertIn(
            "unsupported_addition", assess(cases["facts-2"], "I'll be there tomorrow.")
        )
        self.assertIn(
            "missing_evidence", assess(cases["memory-0"], "You never told me.")
        )
