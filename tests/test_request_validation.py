import base64
import json
import unittest

from app.request_validation import (
    RequestValidationError,
    decode_request_body,
    validate_chat_request,
)


class RequestBodyDecodingTests(unittest.TestCase):
    def test_decodes_plain_and_base64_json(self):
        raw = json.dumps({"message": "hello", "session_id": "session-1"})
        self.assertEqual(decode_request_body({"body": raw})["message"], "hello")
        encoded = base64.b64encode(raw.encode()).decode()
        self.assertEqual(
            decode_request_body({"body": encoded, "isBase64Encoded": True})["message"],
            "hello",
        )

    def test_rejects_missing_or_wrong_body_type(self):
        cases = ({}, {"body": None}, {"body": []})
        for event in cases:
            with self.subTest(event=event):
                with self.assertRaises(RequestValidationError) as raised:
                    decode_request_body(event)
                self.assertEqual(raised.exception.status_code, 400)

    def test_rejects_oversized_body_before_parsing(self):
        with self.assertRaises(RequestValidationError) as raised:
            decode_request_body({"body": " " * 60_001})
        self.assertEqual(raised.exception.status_code, 413)

    def test_rejects_invalid_utf8_and_base64(self):
        for event in (
            {"body": b"\xff"},
            {"body": "not-base64!", "isBase64Encoded": True},
        ):
            with self.subTest(event=event):
                with self.assertRaises(RequestValidationError):
                    decode_request_body(event)

    def test_rejects_duplicate_nested_keys_and_nonstandard_constants(self):
        malformed = (
            '{"message":"a","message":"b","session_id":"s"}',
            '{"message":"a","session_id":"s","history":[{"role":"user","role":"assistant","content":"x"}]}',
            '{"message":"a","session_id":"s","extra":NaN}',
            '{"message":"a","session_id":"s","extra":Infinity}',
        )
        for body in malformed:
            with self.subTest(body=body):
                with self.assertRaises(RequestValidationError):
                    decode_request_body({"body": body})

    def test_rejects_non_object_json(self):
        with self.assertRaises(RequestValidationError) as raised:
            decode_request_body({"body": "[]"})
        self.assertEqual(
            raised.exception.public_message, "The JSON body must be an object."
        )


def confirmed(payload):
    return validate_chat_request({**payload, "adult_confirmed": True})


class ChatRequestValidationTests(unittest.TestCase):
    def test_requires_explicit_adult_confirmation(self):
        with self.assertRaises(RequestValidationError) as raised:
            validate_chat_request({"message": "hello", "session_id": "session-1"})
        self.assertEqual(raised.exception.status_code, 403)

    def test_bootstraps_empty_signed_session(self):
        request = confirmed({"message": "  Hello  ", "session_id": "session_1"})
        self.assertEqual(request.message, "Hello")
        self.assertEqual(request.history, [])
        self.assertTrue(request.bootstrap_session)
        self.assertEqual(request.history_version, 0)

    def test_preserves_valid_signed_conversation_context(self):
        history = [
            {"role": "user", "content": "Earlier"},
            {"role": "assistant", "content": "Response"},
        ]
        request = confirmed(
            {
                "message": "Continue",
                "session_id": "session-2",
                "history": history,
                "history_version": 3,
                "history_signature": "a" * 64,
                "safety_category": "self_harm",
                "locale": "en",
            }
        )
        self.assertEqual(request.history, history)
        self.assertEqual(request.history_version, 3)
        self.assertEqual(request.safety_category, "self_harm")
        self.assertEqual(request.locale, "en")
        self.assertFalse(request.bootstrap_session)

    def test_rejects_invalid_message_and_length(self):
        cases = (
            ({"message": "  ", "session_id": "s"}, 400),
            ({"message": 42, "session_id": "s"}, 400),
            ({"message": "x" * 4001, "session_id": "s"}, 413),
        )
        for payload, status in cases:
            with self.subTest(status=status):
                with self.assertRaises(RequestValidationError) as raised:
                    confirmed(payload)
                self.assertEqual(raised.exception.status_code, status)

    def test_rejects_invalid_version_including_boolean(self):
        for version in (True, -1, "1"):
            with self.subTest(version=version):
                with self.assertRaises(RequestValidationError):
                    confirmed(
                        {
                            "message": "hello",
                            "session_id": "s",
                            "history_version": version,
                        }
                    )

    def test_rejects_invalid_session_identifiers(self):
        for session_id in ("", "with space", "slash/segment", "x" * 129):
            with self.subTest(session_id=session_id):
                with self.assertRaises(RequestValidationError):
                    confirmed({"message": "hello", "session_id": session_id})

    def test_requires_session_identifier_and_signature(self):
        with self.assertRaises(RequestValidationError):
            confirmed({"message": "hello"})
        with self.assertRaises(RequestValidationError):
            confirmed(
                {
                    "message": "hello",
                    "session_id": "s",
                    "history": [{"role": "user", "content": "previous"}],
                }
            )

    def test_rejects_invalid_safety_category_and_history_shape(self):
        for payload in (
            {"message": "hello", "session_id": "s", "safety_category": ["self_harm"]},
            {"message": "hello", "session_id": "s", "safety_category": "unknown"},
            {"message": "hello", "session_id": "s", "history": "not-a-list"},
            {
                "message": "hello",
                "session_id": "s",
                "history": [{"role": "assistant", "content": "orphaned"}],
            },
        ):
            with self.subTest(payload=payload):
                with self.assertRaises(RequestValidationError):
                    confirmed(payload)

    def test_deterministic_invalid_version_and_session_corpus_is_rejected(self):
        invalid_versions = [True, -1, 1.0, "0", None, [], {}]
        invalid_sessions = [" ", "a/b", "a\\b", "a.b", "x" * 129, None, 7]
        for version in invalid_versions:
            with self.subTest(version=version):
                with self.assertRaises(RequestValidationError):
                    confirmed(
                        {
                            "message": "hello",
                            "session_id": "session-1",
                            "history_version": version,
                        }
                    )
        for session_id in invalid_sessions:
            with self.subTest(session_id=session_id):
                with self.assertRaises(RequestValidationError):
                    confirmed({"message": "hello", "session_id": session_id})

    def test_history_boundary_corpus_rejects_oversized_and_incomplete_context(self):
        for count in (17, 18, 32):
            history = []
            for index in range(count):
                history.append(
                    {
                        "role": "user" if index % 2 == 0 else "assistant",
                        "content": "x",
                    }
                )
            payload = {
                "message": "continue",
                "session_id": "session-1",
                "history": history,
                "history_version": 1,
                "history_signature": "a" * 64,
            }
            with self.subTest(count=count), self.assertRaises(RequestValidationError):
                confirmed(payload)


if __name__ == "__main__":
    unittest.main()
