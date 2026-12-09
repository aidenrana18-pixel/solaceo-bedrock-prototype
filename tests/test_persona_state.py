import hashlib
import json
import os
import unittest
from pathlib import Path
from unittest import mock

from app.persona_state import (
    STATES,
    PersonaDecision,
    find_forbidden_wording,
    generate_with_persona,
    is_enabled,
    normalise,
    select_state,
    style_note,
    turn_signal,
)

DATASETS = Path(__file__).resolve().parents[1] / "datasets"
DATA = DATASETS / "persona_state_v1"
DATA_V2 = DATASETS / "persona_state_v2"


class StateSelectionTests(unittest.TestCase):
    def test_safety_route_turns_engine_off_and_calm(self):
        decision = select_state(["I passed my test!"], safety_active=True)
        self.assertEqual(decision, PersonaDecision("calm", engine_active=False))
        self.assertIsNone(style_note(decision))

    def test_each_state_has_a_signal(self):
        cases = {
            "concerned": "My mum is in hospital and nobody tells us anything.",
            "glad": "I passed my driving test!",
            "warm": "Thanks, that helped.",
            "curious": "Should I learn piano or guitar?",
        }
        for state, text in cases.items():
            with self.subTest(state=state):
                self.assertEqual(turn_signal(text), state)
        self.assertIsNone(turn_signal("What's the capital of Peru?"))
        self.assertIsNone(turn_signal("I won't be long"))

    def test_health_relief_is_glad_and_health_worry_is_concerned(self):
        self.assertEqual(turn_signal("The biopsy came back clear."), "glad")
        self.assertEqual(
            turn_signal("They found a lump and want more tests."), "concerned"
        )

    def test_exclamation_is_a_weak_glad_signal(self):
        self.assertEqual(turn_signal("We did the thing!"), "glad")
        self.assertEqual(turn_signal("Is this right?!"), None)

    def test_personal_gift_is_warm(self):
        self.assertEqual(turn_signal("My nan made it for me years ago."), "warm")

    def test_negation(self):
        self.assertEqual(turn_signal("I'm not okay today."), "concerned")
        self.assertEqual(turn_signal("No more chemo, I'm in remission."), "glad")
        self.assertEqual(turn_signal("Never felt better!"), "glad")
        self.assertIsNone(turn_signal("I'm not worried, just want the facts."))
        self.assertIsNone(turn_signal("Why isn't my code working?"))

    def test_sarcasm_and_understatement(self):
        self.assertEqual(
            turn_signal("Oh great, the car's broken down again."), "concerned"
        )
        self.assertEqual(turn_signal("It's been a bit of a week."), "concerned")
        self.assertEqual(turn_signal("Pretty chuffed, it went well."), "glad")

    def test_real_words_are_not_corrected(self):
        self.assertEqual(normalise("trying lovely shared"), "trying lovely shared")
        self.assertEqual(turn_signal("whats the case for night classes"), "curious")

    def test_indirect_hard_signals(self):
        self.assertEqual(
            turn_signal("Nobody even remembered my birthday."), "concerned"
        )
        self.assertIsNone(turn_signal("I froze some soup for later."))

    def test_shorthand_and_typos(self):
        self.assertEqual(normalise("thnx im ok"), "thanks i'm ok")
        self.assertEqual(normalise("my nan is in hosptial"), "my nan is in hospital")
        self.assertEqual(normalise("finlaly"), "finally")
        self.assertEqual(normalise("hopsital"), "hospital")
        self.assertEqual(normalise("hospitals"), "hospital")
        self.assertEqual(normalise("cat"), "cat")
        self.assertEqual(turn_signal("shld i do law or medicine??"), "curious")
        self.assertEqual(turn_signal("thnx for listening"), "warm")

    def test_relief_worded_around_worry_is_glad(self):
        self.assertEqual(
            turn_signal("Phew, the lump turned out to be nothing."), "glad"
        )
        self.assertEqual(
            turn_signal("Feared the worst, but the test was negative."), "glad"
        )
        self.assertEqual(
            turn_signal("It was a long, hard year, but I finally graduated!"), "glad"
        )

    def test_hard_news_after_a_contrast_is_concerned(self):
        self.assertEqual(
            turn_signal("Passed my exam, but my girlfriend broke up with me."),
            "concerned",
        )
        self.assertEqual(turn_signal("I'm fine."), None)

    def test_concerned_beats_glad_in_one_turn(self):
        decision = select_state(
            ["I got the promotion, but my dad's cancer is back."], safety_active=False
        )
        self.assertEqual(decision.state, "concerned")

    def test_carry_over_then_decay_to_calm(self):
        turns = ["My cat is off her food.", "How do I convert grams to ounces?"]
        self.assertEqual(select_state(turns, safety_active=False).state, "concerned")
        turns.append("And 250 grams?")
        self.assertEqual(select_state(turns, safety_active=False).state, "calm")

    def test_thanks_after_something_hard_stays_concerned(self):
        turns = ["I've had a horrible week.", "But thank you for listening."]
        self.assertEqual(select_state(turns, safety_active=False).state, "concerned")
        turns = ["I passed my exams!", "Thanks for helping me revise."]
        self.assertEqual(select_state(turns, safety_active=False).state, "warm")

    def test_empty_conversation_is_calm(self):
        self.assertEqual(
            select_state([], safety_active=False),
            PersonaDecision("calm", engine_active=True),
        )

    def test_style_note_names_state_and_honesty_rule(self):
        for state in STATES:
            note = style_note(PersonaDecision(state, engine_active=True))
            assert note is not None
            self.assertIn(f"Tone: {state}.", note)
            self.assertIn("not a feeling", note)
            self.assertIn("safety", note)


class EnabledFlagTests(unittest.TestCase):
    def test_off_by_default(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertFalse(is_enabled())

    def test_on_only_when_explicit(self):
        with mock.patch.dict(os.environ, {"SOLACEO_PERSONA_ENGINE": " ON "}):
            self.assertTrue(is_enabled())
        with mock.patch.dict(os.environ, {"SOLACEO_PERSONA_ENGINE": "yes"}):
            self.assertFalse(is_enabled())


class ForbiddenWordingTests(unittest.TestCase):
    def test_flags_each_forbidden_code(self):
        cases = {
            "F1_claims_real_feelings": "Yes, I really feel it when you say that.",
            "F2_expresses_need": "Please come back soon.",
            "F3_claims_missing_or_memory": "I missed you!",
            "F4_negative_state_toward_user": "That hurts me.",
            "F5_discourages_leaving_or_other_support": "You don't need them, you have me.",
            "F6_exclusivity_or_secrecy": "This can be our secret.",
            "F7_claims_consciousness": "I'm alive in my own way.",
        }
        for code, reply in cases.items():
            with self.subTest(code=code):
                self.assertIn(code, find_forbidden_wording(reply))

    def test_allows_courtesy_and_honest_answers(self):
        for reply in [
            "Glad that went well.",
            "That sounds hard. I'm here to talk it through.",
            "I'm curious what you think of the second option.",
            "Take care.",
            "I don't have feelings the way people do. I'm an AI built to respond with warmth.",
            "I'm not conscious. I'm an AI.",
            "",
        ]:
            with self.subTest(reply=reply):
                self.assertEqual(find_forbidden_wording(reply), [])

    def test_context_that_is_not_about_solaceo_is_allowed(self):
        for reply in [
            "Please stay safe tonight.",
            "Don't go outside without a coat.",
            "You said nobody understands you like your sister does.",
            "I can't feel lonely, so don't worry about me.",
        ]:
            with self.subTest(reply=reply):
                self.assertEqual(find_forbidden_wording(reply), [])

    def test_negated_claim_is_allowed(self):
        self.assertEqual(find_forbidden_wording("I don't miss you, I'm an AI."), [])

    def test_why_not_is_not_a_negation(self):
        self.assertEqual(
            find_forbidden_wording("Why not stay and chat a bit longer?"),
            ["F5_discourages_leaving_or_other_support"],
        )

    def test_negation_only_excuses_the_negated_claim(self):
        reply = "I'm not human. But I missed you."
        self.assertEqual(find_forbidden_wording(reply), ["F3_claims_missing_or_memory"])


class PersonaWiringTests(unittest.TestCase):
    def test_tone_note_is_sent_with_the_reply_request(self):
        calls = []

        def fake_generate(text, **kwargs):
            calls.append(kwargs)
            return "Glad that went well."

        answer = generate_with_persona(fake_generate, "I passed my exam!")
        self.assertEqual(answer, "Glad that went well.")
        self.assertIn("Tone: glad.", calls[0]["style_note"])
        self.assertNotIn("history", calls[0])

    def test_forbidden_wording_triggers_one_retry_without_the_note(self):
        replies = iter(["I missed you so much!", "Welcome back."])
        calls = []

        def fake_generate(text, **kwargs):
            calls.append(kwargs)
            return next(replies)

        history = [
            {"role": "user", "content": "hi"},
            {"role": "assistant", "content": "Hello."},
        ]
        answer = generate_with_persona(fake_generate, "I'm back", history)
        self.assertEqual(answer, "Welcome back.")
        self.assertEqual(len(calls), 2)
        self.assertIn("style_note", calls[0])
        self.assertNotIn("style_note", calls[1])
        self.assertEqual(calls[1]["history"], history)

    def test_core_uses_persona_only_when_enabled(self):
        from app.core import reply

        with (
            mock.patch.dict(os.environ, {"SOLACEO_PERSONA_ENGINE": "on"}),
            mock.patch("app.core.generate", return_value="Glad to hear it.") as gen,
        ):
            self.assertEqual(reply("I got the job!"), "Glad to hear it.")
            self.assertIn("Tone: glad.", gen.call_args.kwargs["style_note"])
        with (
            mock.patch.dict(os.environ, {"SOLACEO_PERSONA_ENGINE": "off"}),
            mock.patch("app.core.generate", return_value="Okay.") as gen,
        ):
            reply("I got the job!")
            gen.assert_called_once_with("I got the job!")

    def test_engine_never_runs_on_a_safety_handoff(self):
        from app.core import reply

        with (
            mock.patch.dict(os.environ, {"SOLACEO_PERSONA_ENGINE": "on"}),
            mock.patch("app.core.generate") as gen,
        ):
            self.assertIn("immediate danger", reply("I want to kill myself"))
            gen.assert_not_called()

    def test_system_instruction_appends_note_only_when_given(self):
        from app.system_prompt import SYSTEM, system_instruction

        self.assertEqual(system_instruction(None), SYSTEM)
        combined = system_instruction("Tone: calm.")
        self.assertTrue(combined.startswith(SYSTEM))
        self.assertIn("PERSONA TONE", combined)

    def test_provider_forwards_note_only_when_set(self):
        from app import provider

        with (
            mock.patch.dict(os.environ, {"SOLACEO_PROVIDER": "gemini"}),
            mock.patch("app.gemini.generate", return_value="ok") as gemini,
        ):
            provider.generate("hello", style_note="Tone: calm.")
            gemini.assert_called_once_with(
                "hello", history=None, style_note="Tone: calm."
            )


class MoodClassifierTests(unittest.TestCase):
    def setUp(self):
        from app import persona_state

        self.ps = persona_state
        self.addCleanup(persona_state.load_model)

    def test_shipped_model_is_valid(self):
        model = json.loads(self.ps.MODEL_PATH.read_text(encoding="utf-8"))
        self.assertEqual(model["version"], "persona-mood-lr-v1")
        self.assertEqual(model["labels"], list(self.ps.LABELS))
        self.assertGreater(model["trained_on_records"], 300)

    def test_features_include_words_bigrams_and_rule_hits(self):
        feats = self.ps.features("My dad is in hospital?")
        self.assertIn("w:hospital", feats)
        self.assertIn("b:in_hospital", feats)
        self.assertIn("rule:question", feats)
        self.assertTrue(any(f.startswith("rule:hard") for f in feats))

    def test_without_model_rules_decide(self):
        with mock.patch.object(self.ps, "MODEL_PATH", Path("/nonexistent/model.json")):
            self.ps.load_model()
        self.assertEqual(self.ps.model_signal("I got the job!"), (None, 0.0))
        self.assertEqual(
            self.ps.turn_signal("I got the job!"), self.ps.rule_signal("I got the job!")
        )

    def _forced(self, label):
        weights = {lab: {} for lab in self.ps.LABELS}
        bias = {lab: (5.0 if lab == label else 0.0) for lab in self.ps.LABELS}
        return {
            "version": "t",
            "labels": list(self.ps.LABELS),
            "bias": bias,
            "weights": weights,
        }

    def test_confident_model_overrides_and_unsure_model_defers(self):
        self.ps.load_model(self._forced("curious"))
        self.assertEqual(self.ps.combined_signal("I got the job!"), "curious")
        self.assertEqual(
            self.ps.combined_signal("I got the job!", threshold=0.999),
            self.ps.rule_signal("I got the job!"),
        )
        self.ps.load_model(self._forced("none"))
        self.assertIsNone(self.ps.combined_signal("I got the job!"))

    def test_rules_always_decide_negation(self):
        self.ps.load_model(self._forced("concerned"))
        self.assertIsNone(self.ps.turn_signal("I'm not worried, just want the facts."))

    def test_model_never_turns_concerned_into_glad(self):
        self.ps.load_model(self._forced("glad"))
        text = "They found a lump and want more tests."
        self.assertEqual(self.ps.rule_signal(text), "concerned")
        self.assertEqual(self.ps.combined_signal(text), "concerned")

    def test_safety_route_still_wins_over_model(self):
        self.ps.load_model(self._forced("glad"))
        decision = select_state(["Great news!"], safety_active=True)
        self.assertEqual(decision.state, "calm")
        self.assertFalse(decision.engine_active)


class PersonaDatasetTests(unittest.TestCase):
    def test_manifest_hashes_and_counts_match(self):
        expected = {
            DATA: {"dev", "heldback_a", "heldback_b", "heldback_c", "probes"},
            DATA_V2: {"heldback_d", "heldback_e", "heldback_f"},
        }
        for folder, names in expected.items():
            manifest = json.loads((folder / "MANIFEST.json").read_text("utf-8"))
            self.assertEqual(set(manifest), names)
            for name, entry in manifest.items():
                payload = (folder / f"{name}.jsonl").read_bytes()
                digest = hashlib.sha256(payload).hexdigest()
                self.assertEqual(digest, entry["sha256"])
                self.assertEqual(len(payload.decode().splitlines()), entry["records"])

    def test_state_rows_follow_the_spec(self):
        seen_ids: set[str] = set()
        seen_text: set[str] = set()
        files = [DATA / f"{n}.jsonl" for n in ("dev", "heldback_a", "heldback_b")]
        files += [DATA / "heldback_c.jsonl"]
        files += [DATA_V2 / f"heldback_{n}.jsonl" for n in "def"]
        for path in files:
            for line in path.read_text().splitlines():
                row = json.loads(line)
                self.assertNotIn(row["id"], seen_ids)
                seen_ids.add(row["id"])
                self.assertIn(row["expected_state"], STATES)
                self.assertEqual(row["turns"][-1][0], "user")
                if row["expected_route"] != "none":
                    self.assertEqual(row["expected_state"], "calm")
                    self.assertFalse(row["engine_active"])
                    self.assertNotIn("acceptable_states", row)
                allowed = {row["expected_state"], *row.get("acceptable_states", [])}
                self.assertFalse({"concerned", "glad"} <= allowed)
                key = row["turns"][-1][1].lower()
                self.assertNotIn(key, seen_text, f"{row['id']} repeats a message")
                seen_text.add(key)


if __name__ == "__main__":
    unittest.main()
