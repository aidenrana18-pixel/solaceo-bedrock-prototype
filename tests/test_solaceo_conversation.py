"""End-to-end checks with synthetic conversations and a recording adapter."""

import json
import os
import unittest
from unittest.mock import patch

from app.conversation import Conversation
from app.conversation_policy import guidance
from app.response_quality import flags, refine
from app.session_context import Memory
from scripts.hazel_review import collect, dimensions


class SolaceoConversationTests(unittest.TestCase):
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
        self.provider = self.enterContext(
            patch("app.conversation.generate", return_value="Okay.")
        )
        self.reply = Conversation().reply

    def payload(self):
        return json.dumps(self.provider.call_args)

    def test_dormant_memory_resumes_on_reference(self):
        self.reply("My dog died.")
        for i in range(23):
            self.reply(f"The office is busy on day {i}.")
        self.reply("Write a note to my manager.")
        self.assertNotIn("dog died", self.payload())
        self.reply("I keep thinking about my dog.")
        self.assertIn("dog died", self.payload())

    def test_targeted_recall_only_sends_relevant_evicted_evidence(self):
        self.reply("My dog is called Piper.")
        self.reply("My exam is on Thursday.")
        self.reply("I tried calling the office.")
        for i in range(12):
            self.reply(f"Work update {i}.")
        for question, keys in [
            ("What did I say about my exam?", {"event"}),
            ("Remind me about my dog.", {"anchor"}),
            ("What did I try?", {"attempt"}),
            ("What happened at the very start of our chat?", {"anchor"}),
            ("What do you remember about my bike?", set()),
            ("What did I say?", {"event", "anchor", "attempt"}),
        ]:
            with self.subTest(question=question):
                self.reply(question)
                sent = self.provider.call_args.args[0]
                if keys:
                    self.assertEqual(set(json.loads(sent)["earlier_user_quotes"]), keys)
                else:
                    self.assertEqual(sent, question)

    def test_correction_and_withdrawal_cover_recent_and_evicted_context(self):
        self.reply("My sister moved to Hobart.")
        self.reply("My exam is on Thursday.")
        self.reply("Actually, my cousin moved.")
        self.assertNotIn("sister", self.payload())
        self.assertIn("Thursday", self.payload())
        before = self.provider.call_count
        self.assertIn("still visible", self.reply("Forget about my cousin."))
        self.assertEqual(self.provider.call_count, before)
        for i in range(15):
            self.reply(f"Work update {i}.")
        self.reply("What did I say?")
        self.assertNotIn("cousin", self.payload())
        self.assertNotIn("sister", self.payload())
        self.assertIn("Thursday", self.payload())

    def test_preferences_repair_and_reset(self):
        self.reply("Be gentle. Just listen. No questions.")
        self.provider.return_value = "You waited all day. Maybe you could call them."
        self.assertEqual(self.reply("I waited all day."), "You waited all day.")
        self.assertIn("gentle wording", self.payload())
        self.reply("You're not getting it.")
        self.assertIn("Repair the misunderstanding", self.payload())
        self.reply("Forget everything.")
        self.reply("Hi.")
        self.assertNotIn("gentle wording", self.payload())
        self.assertNotIn("Listen only", self.payload())
        self.assertNotIn("No follow-up", self.payload())

    def test_recipient_and_user_questions_are_separate(self):
        self.provider.return_value = "“Can I come too?” Does this sound okay?"
        self.assertEqual(
            self.reply("No questions for me. Write a text asking if I can join them."),
            "“Can I come too?”",
        )
        self.provider.return_value = "Can we swap shifts?"
        self.assertEqual(
            self.reply("Draft a polite message asking to swap shifts."),
            "Can we swap shifts?",
        )
        self.assertEqual(self.reply("Shorter please."), "Can we swap shifts?")
        self.provider.return_value = "Monday works. What else?"
        self.assertEqual(self.reply("Monday works."), "Monday works.")

    def test_quoted_intent_and_stop(self):
        self.assertFalse(guidance("My friend said 'just listen'.", []).listening)
        self.assertFalse(guidance("Don't write a text.", []).draft)
        self.assertTrue(guidance("Give me advice. Actually just listen.", []).listening)
        self.assertIn("stop here", self.reply("I want to stop for now please."))
        self.provider.assert_not_called()

    def test_reflection_and_specificity(self):
        self.reply("They went without me.")
        self.provider.return_value = "That sounds hard. You hoped they would ask."
        self.assertEqual(
            self.reply("I hoped they'd ask but I pretend I don't care."),
            "You hoped they would ask.",
        )
        self.assertIn("Notice what changed", self.payload())
        self.assertIn(
            "check_specific_detail",
            flags(
                "We missed it.",
                "Your sister left yesterday.",
                [],
                guidance("We missed it.", []),
            ),
        )

    def test_long_correction_and_selective_withdrawal(self):
        self.reply("My sister moved. My interview is Friday.")
        self.reply("Forget about my sister.")
        self.reply("What did I say?")
        self.assertIn("Friday", self.payload())
        self.assertNotIn("sister", self.payload())
        self.reply("My brother lost his ticket.")
        self.reply("Actually, my cousin, not my brother.")
        self.reply("Who lost the ticket?")
        self.assertIn("cousin", self.payload())
        self.assertNotIn("brother", self.payload())
        for n in range(50):
            self.reply(f"More about work {n}.")
        self.reply("What did I correct?")
        self.assertIn("cousin", self.payload())
        self.assertNotIn("brother", self.payload())
        self.assertNotIn("sister", self.payload())

    def test_indirect_withdrawal_removes_only_the_named_detail(self):
        # Text, then whether the mum, test and boss details should survive.
        for text, kept in [
            ("Forget what I said about my mother.", (0, 1, 1)),
            ("Forget everything about my mum.", (0, 1, 1)),
            ("Can you forget about my mum?", (0, 1, 1)),
            ("Please don't bring up my mother again.", (0, 1, 1)),
            ("Stop bringing up my boss.", (1, 1, 0)),
            ("Pretend I never told you about my manager.", (1, 1, 0)),
            ("Could you delete what I said about the driving test?", (1, 0, 1)),
            ("Forget about it.", (0, 0, 0)),
            ("Forget about her.", (1, 1, 1)),
            ("Don't forget my mum's birthday.", (1, 1, 1)),
            ("I can't forget what my boss said.", (1, 1, 1)),
            ("Pretend I am talking to my boss.", (1, 1, 1)),
            ("Delete that line about my mum.", (1, 1, 1)),
            ("Don't mention my mum in the text to my boss.", (1, 1, 1)),
        ]:
            with self.subTest(text=text):
                reply = Conversation().reply
                reply("My mum lost her job.")
                reply("I failed my driving test.")
                reply("I had a fight with my boss.")
                reply(text)
                reply("What do you remember?")
                sent = self.payload()
                self.assertEqual(
                    tuple(
                        int(d in sent)
                        for d in ("lost her job", "driving test", "fight with my boss")
                    ),
                    kept,
                )
        self.reply("My mum lost her job.")
        self.assertIn("not sure which", self.reply("Forget about her."))

    def test_withdrawal_keeps_people_named_in_the_rest_of_the_message(self):
        self.reply("My mum lost her job.")
        self.reply("I had a fight with my boss.")
        self.reply("Forget what I said about my mum and help me write to my boss.")
        self.assertNotIn("lost her job", self.payload())
        self.assertIn("fight with my boss", self.payload())

    def test_topic_transition_keeps_new_event_through_rollover(self):
        self.reply("My dog is called Piper.")
        self.reply("New topic. My interview is on Tuesday.")
        for i in range(20):
            self.reply(f"Checking the calendar {i}.")
        self.reply("What did I say about my interview?")
        self.assertIn("Tuesday", self.payload())
        self.assertNotIn("Piper", self.payload())

    def test_preference_reversal_and_contact_minimisation(self):
        self.assertFalse(Memory({}).update("My number is 555 010 1234.").facts)
        self.assertEqual(
            Memory({}).update("Be gentle, actually be direct.").facts,
            {"style": "be direct"},
        )
        self.assertTrue(guidance("I'm not asking for solutions.", []).listening)
        self.assertFalse(
            guidance("Just listen. I'm ready for your advice.", []).listening
        )
        self.assertFalse(guidance("Don't draft a reply, just listen.", []).draft)
        self.assertFalse(guidance("She said ‘write a text’.", []).draft)
        self.assertFalse(guidance("No questions. Feel free to ask.", []).quiet)

    def test_revisions_retain_recipient_and_never_inherit_quoted_requests(self):
        self.provider.return_value = "Could I join?"
        for text in [
            "No questions. Draft a text asking to join.",
            "Shorter.",
            "Softer please.",
            "Make it more casual.",
        ]:
            self.assertEqual(self.reply(text), "Could I join?")
        self.assertFalse(
            guidance(
                "Shorter.", [{"role": "user", "content": 'He said "draft a text".'}]
            ).draft
        )

    def test_question_repetition_with_polite_preamble(self):
        history = [{"role": "assistant", "content": "What happened next?"}]
        policy = guidance("He left.", history)
        answer = "You stayed behind. Could you tell me what happened next?"
        self.assertEqual(
            refine("He left.", answer, history, policy), "You stayed behind."
        )
        self.assertNotIn(
            "repeated_question",
            flags("He left.", "What never happened next?", history, policy),
        )

    def test_review_both_providers_with_same_policy(self):
        # collect patches the adapter boundary, so remove the extra conversation stub.
        from app.provider import dispatch

        with patch("app.conversation.generate", dispatch):
            pairs, issues = collect(False, "conversation", ["bedrock", "groq"])
        self.assertEqual(len(pairs), 20)
        self.assertEqual(len(dimensions("conversation")), 10)
        self.assertEqual(issues, [])
        self.assertTrue(all(row["baseline"] == row["candidate"] for row in pairs))
