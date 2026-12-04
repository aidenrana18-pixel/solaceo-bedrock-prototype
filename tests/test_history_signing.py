import os
import unittest
from unittest.mock import patch

from app.history_signing import (
    HistoryIntegrityError,
    sign_history,
    validate_history,
    verify_history_signature,
)


class HistorySigningTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"SOLACEO_HISTORY_SIGNING_KEY": "k" * 48})
        from app.history_signing import _key

        _key.cache_clear()
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(_key.cache_clear)
        self.history = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there"},
        ]

    def test_signature_round_trip_is_bound_to_identity_and_session(self):
        signature = sign_history("principal-a", "session-a", self.history)
        self.assertTrue(
            verify_history_signature(
                signature, "principal-a", "session-a", self.history
            )
        )
        self.assertFalse(
            verify_history_signature(
                signature, "principal-b", "session-a", self.history
            )
        )
        self.assertFalse(
            verify_history_signature(
                signature, "principal-a", "session-b", self.history
            )
        )

    def test_tampering_invalidates_signature(self):
        signature = sign_history("principal-a", "session-a", self.history)
        changed = [*self.history]
        changed[0] = {"role": "user", "content": "Changed"}
        self.assertFalse(
            verify_history_signature(signature, "principal-a", "session-a", changed)
        )

    def test_missing_or_short_key_fails_closed(self):
        from app.history_signing import _key

        for key_value, secret_arn in (("short", ""), ("", "")):
            with self.subTest(key_length=len(key_value)):
                with patch.dict(
                    os.environ,
                    {
                        "SOLACEO_HISTORY_SIGNING_KEY": key_value,
                        "SOLACEO_HISTORY_SIGNING_SECRET_ARN": secret_arn,
                    },
                ):
                    _key.cache_clear()
                    with self.assertRaises(HistoryIntegrityError):
                        sign_history("p", "s", self.history)

    def test_key_loads_secret_manager_value_and_fails_closed_on_lookup_error(self):
        from app.history_signing import _key

        with patch.dict(
            os.environ,
            {
                "SOLACEO_HISTORY_SIGNING_KEY": "",
                "SOLACEO_HISTORY_SIGNING_SECRET_ARN": "arn:aws:secretsmanager:region:acct:secret:test",
                "AWS_REGION": "ap-southeast-2",
            },
        ):
            with patch("boto3.client") as client:
                client.return_value.get_secret_value.return_value = {
                    "SecretString": "s" * 48
                }
                _key.cache_clear()
                self.assertEqual(_key(), b"s" * 48)
                client.assert_called_once_with(
                    "secretsmanager", region_name="ap-southeast-2"
                )

            with patch("boto3.client") as client:
                client.return_value.get_secret_value.side_effect = RuntimeError(
                    "offline"
                )
                _key.cache_clear()
                with self.assertRaises(HistoryIntegrityError):
                    _key()

    def test_history_rejects_malformed_items_content_and_total_size(self):
        invalid_histories = (
            {},
            [{"role": "user", "content": "hello", "extra": "field"}],
            [{"role": "user", "content": 42}],
            [{"role": "user", "content": " "}],
            [{"role": "user", "content": "x" * 4_001}],
            [
                {"role": "user", "content": "x" * 2_001},
                {"role": "assistant", "content": "y" * 2_001},
                {"role": "user", "content": "z" * 2_001},
                {"role": "assistant", "content": "w" * 2_001},
            ],
        )
        for history in invalid_histories:
            with self.subTest(
                history_type=type(history).__name__, size=len(str(history))
            ):
                with self.assertRaises(HistoryIntegrityError):
                    validate_history(history)

    def test_signing_rejects_invalid_identity_session_version_and_category(self):
        invalid_arguments = (
            ("", "session-a", 1, None),
            ("p" * 257, "session-a", 1, None),
            ("principal-a", "bad/session", 1, None),
            ("principal-a", "session-a", True, None),
            ("principal-a", "session-a", -1, None),
            ("principal-a", "session-a", 1.5, None),
            ("principal-a", "session-a", 1, "unknown_category"),
        )
        for principal, session_id, version, category in invalid_arguments:
            with self.subTest(
                principal_length=len(principal), version=version, category=category
            ):
                with self.assertRaises(HistoryIntegrityError):
                    sign_history(
                        principal,
                        session_id,
                        self.history,
                        history_version=version,
                        safety_category=category,
                    )

    def test_verifier_rejects_malformed_signature_types_and_encodings(self):
        for signature in (None, 42, "A" * 64, "f" * 63, "g" * 64):
            with self.subTest(signature_type=type(signature).__name__):
                self.assertFalse(
                    verify_history_signature(
                        signature, "principal-a", "session-a", self.history
                    )
                )

    def test_history_roles_must_alternate_and_end_with_assistant(self):
        with self.assertRaises(HistoryIntegrityError):
            validate_history([{"role": "assistant", "content": "spoof"}])
        with self.assertRaises(HistoryIntegrityError):
            validate_history([{"role": "user", "content": "unfinished"}])

    def test_history_is_bounded(self):
        with self.assertRaises(HistoryIntegrityError):
            validate_history([{"role": "user", "content": "x"}] * 17)

    def test_non_string_safety_state_is_rejected(self):
        with self.assertRaises(HistoryIntegrityError):
            sign_history(
                "principal-a", "session-a", self.history, safety_category=["emergency"]
            )

    def test_signature_covers_safety_state_and_monotonic_version(self):
        signature = sign_history(
            "principal-a",
            "session-a",
            self.history,
            history_version=7,
            safety_category="self_harm",
        )
        self.assertTrue(
            verify_history_signature(
                signature,
                "principal-a",
                "session-a",
                self.history,
                history_version=7,
                safety_category="self_harm",
            )
        )
        self.assertFalse(
            verify_history_signature(
                signature,
                "principal-a",
                "session-a",
                self.history,
                history_version=6,
                safety_category="self_harm",
            )
        )
        self.assertFalse(
            verify_history_signature(
                signature,
                "principal-a",
                "session-a",
                self.history,
                history_version=7,
                safety_category=None,
            )
        )

    def test_deterministic_history_mutation_corpus_never_verifies(self):
        import random

        rng = random.Random(20261204)
        for case in range(100):
            pair_count = rng.randint(1, 8)
            history = []
            for turn in range(pair_count):
                history.extend(
                    [
                        {
                            "role": "user",
                            "content": f"user-{case}-{turn}-"
                            + "x" * rng.randint(1, 30),
                        },
                        {
                            "role": "assistant",
                            "content": f"assistant-{case}-{turn}-"
                            + "y" * rng.randint(1, 30),
                        },
                    ]
                )
            signature = sign_history(
                "principal-a",
                f"session-{case}",
                history,
                history_version=case,
                safety_category=None,
            )
            mutated = [dict(item) for item in history]
            index = rng.randrange(len(mutated))
            mutated[index]["content"] += "!"
            self.assertFalse(
                verify_history_signature(
                    signature,
                    "principal-a",
                    f"session-{case}",
                    mutated,
                    history_version=case,
                    safety_category=None,
                )
            )

    def test_signature_replay_across_versions_and_safety_categories_fails(self):
        signature = sign_history(
            "principal-a",
            "session-a",
            self.history,
            history_version=9,
            safety_category="self_harm",
        )
        for version, category in (
            (8, "self_harm"),
            (10, "self_harm"),
            (9, None),
            (9, "emergency"),
        ):
            with self.subTest(version=version, category=category):
                self.assertFalse(
                    verify_history_signature(
                        signature,
                        "principal-a",
                        "session-a",
                        self.history,
                        history_version=version,
                        safety_category=category,
                    )
                )


if __name__ == "__main__":
    unittest.main()
