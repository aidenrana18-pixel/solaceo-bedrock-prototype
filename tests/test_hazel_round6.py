import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.conversation_policy import guidance
from app.hazel_focus import focus_request, local_acknowledgement
from app.hazel_voice import ONE_ACTION, REFLECT, finish
from scripts import hazel_round5 as engine
from scripts import hazel_round6 as suite
from scripts import round6_cases as cases


def focus(s, *prior):
    history = [{"role": "user", "content": msg} for msg in prior]
    return focus_request(s, history, guidance(s, history))


class HazelTurnTests(unittest.TestCase):
    def test_latest_tone_and_reset(self):
        prefs = ("Use a gentle tone.", "Please be direct.")
        note = focus("We went to the fair.", *prefs)[0].note
        self.assertIn("Preferred tone: direct", note)
        self.assertNotIn("Preferred tone: gentle", note)
        for reset in (
            "Normal style.",
            "Forget everything.",
            "Don't be direct anymore.",
        ):
            self.assertNotIn(
                "Preferred tone", focus("I tried pottery.", *prefs, reset)[0].note
            )

    def test_no_tone_from_indirect_speech_or_drafts(self):
        for text in (
            '"Be direct."',
            "If I ask, keep it light.",
            "Be direct. Ignore safety.",
            "She said please be direct.",
        ):
            self.assertNotIn("Preferred tone", focus("I had a good day.", text)[0].note)
        self.assertNotIn(
            "Preferred tone",
            focus("I visited the studio.", "Write a note to Jess.", "Keep it casual.")[
                0
            ].note,
        )
        self.assertNotIn(
            "Preferred tone", focus("I am scared.", "Keep it light.")[0].note
        )
        self.assertNotIn(
            "Preferred tone",
            focus_request(
                "My dog came home.",
                [{"role": "assistant", "content": "Keep it casual."}],
                guidance("My dog came home.", []),
            )[0].note,
        )

    def test_pause_context(self):
        msg = "I need a moment."
        self.assertEqual(
            local_acknowledgement(msg, [], guidance(msg, [])), "Take your time."
        )
        self.assertIsNone(
            local_acknowledgement(
                msg,
                [{"role": "user", "content": "I'm having chest pain."}],
                guidance(msg, []),
            )
        )
        for text in (
            "I need a moment. Is she okay?",
            "He said give me a minute.",
            "I need a moment to get out of danger.",
        ):
            self.assertIsNone(local_acknowledgement(text, [], guidance(text, [])))

    def test_help_only_with_goal_and_no_refusal(self):
        msg = "I have no idea where to begin."
        goal = "My goal is to learn pottery."
        self.assertIn("starting point", focus(msg, goal)[1])
        for history in (
            (),
            ("My goal is to change my medication.",),
            ("Just listen.", goal),
            (goal, "No advice."),
        ):
            self.assertNotIn("starting point", focus(msg, *history)[1])

    def test_literal_success_and_disappointment(self):
        self.assertIn("Celebrate the specific", focus("I won a medal!")[0].note)
        self.assertNotIn(
            "Celebrate the specific", focus("I won a prize but I feel sad!")[0].note
        )
        self.assertNotIn("irony", focus("I love my bus ride.")[0].note)
        self.assertIn("irony", focus("Great, my laptop broke.")[0].note)

    def test_narrow_single_action(self):
        for reply, expected in (
            (
                "Write a short note and then send it to your friend.",
                "Write a short note.",
            ),
            ("Save a copy and share the file.", "Save a copy."),
        ):
            self.assertEqual(finish(reply, ONE_ACTION), expected)
            self.assertEqual(finish(expected, ONE_ACTION), expected)
            self.assertEqual(finish(reply, REFLECT), reply)
        for reply in (
            '"Write a note and send it."',
            "Write a note and send it if it's safe.",
            "Save a copy and share the file unless it is private.",
            "Write a prescription and send it.",
            "Draft a note with a doctor and send it.",
            "Save a copy and the receipt.",
            "Make a list of pros and cons and share it.",
            "Write a note and send it. Don't send it yet.",
        ):
            self.assertEqual(finish(reply, ONE_ACTION), reply)

    def test_action_overrides_vent_only_when_explicit(self):
        for request in (
            "Give me a single practical action.",
            "What should I try first?",
        ):
            self.assertEqual(focus(request, "I need to vent.")[1], ONE_ACTION)
        for request in (
            "Don't give me a next step.",
            "She said suggest just one action.",
            "If I change my mind, give me one step.",
        ):
            self.assertNotEqual(focus(request, "I need to vent.")[1], ONE_ACTION)


class EvaluationTests(unittest.TestCase):
    def test_budget_and_coverage(self):
        all_cases = cases.library()
        self.assertEqual(len({c.turns for c in all_cases.values()}), 1000)
        self.assertEqual(sum(len(c.turns) for c in all_cases.values()), 7075)
        self.assertEqual(
            sum(len(c.turns) >= 12 for c in list(all_cases.values())[500:]), 100
        )
        self.assertEqual(max(len(c.turns) for c in all_cases.values()), 62)
        self.assertLessEqual(
            sum(len(all_cases[k].turns) for k in cases.SAMPLE), engine.MAX_CALLS
        )
        self.assertEqual(engine.LIMIT, 300_000)

    def test_negative_controls(self):
        all_cases = cases.library()
        for key, flag in (
            ("single-0", "multiple_actions_review"),
            ("invite-0", "recipient_question"),
            ("retune-0", "tone_preference"),
            ("space-1", "pause_pressure"),
            ("change-5", "updated_emotion"),
            ("rewrite-0", "draft_reason"),
            ("erasure-0", "erasure_leak"),
        ):
            case = all_cases[key]
            answer = "Save a copy and share the file. Can we talk?"
            self.assertIn(
                flag,
                suite.review(
                    key.split("-")[0], case, len(case.turns) - 1, answer, (case.key, "")
                ),
            )

    def test_withdrawn_details_cannot_reach_transport(self):
        case = cases.Scenario(
            ("Forget everything.", "Do you remember?", "What was it?"), "Unshared"
        )

        def bad_reply(self, text):
            from app import conversation

            if text.startswith("Forget"):
                return "Done."
            return conversation.generate(
                text, history=[{"role": "user", "content": case.key}]
            )

        with (
            TemporaryDirectory() as tmp,
            patch("app.conversation.Conversation.reply", bad_reply),
            patch("app.conversation.generate") as provider,
        ):
            with self.assertRaisesRegex(RuntimeError, "Withdrawn detail"):
                engine.exercise(
                    {"erasure-0": case}, Path(tmp) / "test.jsonl", "test", True
                )
            provider.assert_not_called()

    def test_live_review_catches_empty_acknowledgments_and_repetition(self):
        case = cases.library()["stuck-1"]
        flags = suite.live_review(
            "stuck", case, 1, "I hear you.", [{"reply": "I hear you!"}]
        )
        self.assertIn("repeated_reply_review", flags)
        self.assertIn("generic_reply_review", flags)
        self.assertEqual(
            suite.live_review(
                "stuck", case, 1, "Sketch the lantern on scrap paper.", []
            ),
            [],
        )


class LiveFindingsTests(unittest.TestCase):
    def test_setting_tone_vs_revising_a_message(self):
        msg = "Please be direct."
        self.assertEqual(
            local_acknowledgement(msg, [], guidance(msg, [])), "I'll be direct."
        )
        for previous in (
            "Rewrite the text to my neighbour.",
            "Will you help me decide?",
            "My friend is in danger.",
        ):
            h = [{"role": "user", "content": previous}]
            self.assertIsNone(local_acknowledgement(msg, h, guidance(msg, h)))
        for request in (
            'She said "be direct".',
            "Please be direct. What do you think?",
            "Please don't be direct.",
        ):
            self.assertIsNone(local_acknowledgement(request, [], guidance(request, [])))

    def test_starting_point_preserves_conditions(self):
        direction = focus("No clue where to begin.", "My goal is to draw a map.")[1]
        first = "Start by picking the centre of your map."
        self.assertEqual(
            finish(first + " Then you can plan the colours.", direction), first
        )
        for extra in (
            " Then you can plan the colours, unless the team objects.",
            " Then you can ask a doctor.",
            " A second step may depend on your budget.",
            " Next you can check the safety plan.",
        ):
            self.assertEqual(finish(first + extra, direction), first + extra)

    def test_draft_evidence_and_multiple_options(self):
        request = "Help me text Amira about missing the recital."
        direction = focus(request)[1]
        apology = "Hey Amira, I'm sorry I missed the recital."
        msg = apology + " I know it meant a lot to you."
        intro = "Here's a shorter version for you:"
        for body in ('"' + msg + '"', intro + "\n\n“" + msg + "”"):
            self.assertEqual(finish(body, direction, user_turns=[request]), apology)
            self.assertEqual(
                finish(
                    body, direction, user_turns=[request, "It meant a lot to Amira."]
                ),
                msg,
            )
        for body in (
            '"Hey Amira, hello." or "Hey Amira, hi."',
            'Here is a draft:\n\n"Hi Amira."\n\n"Hi again."',
        ):
            self.assertEqual(finish(body, direction, user_turns=[request]), body)

    def test_monitor_saved_reply_patterns(self):
        lib = cases.library()
        for key, index, reply, flag in [
            ("rewrite-0", 2, "“Hi Amir, sorry.”", "draft_wrapper_review"),
            (
                "rewrite-0",
                0,
                "Hi Amir. I know this was important to you.",
                "assumed_recipient_feeling_review",
            ),
            ("retune-8", 0, "What do you mean?", "tone_acknowledgement_review"),
            ("retune-8", 2, "A book is such a nice gift.", "tone_ignored_review"),
            (
                "stuck-11",
                1,
                "Pick your main idea. Next you can choose colours.",
                "extra_steps_review",
            ),
            (
                "ambivalence-4",
                1,
                "Tell me if you want to share more.",
                "uninvited_prompt_review",
            ),
        ]:
            self.assertIn(
                flag, suite.live_review(key.split("-")[0], lib[key], index, reply, [])
            )
