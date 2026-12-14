import json
import unittest
from io import BytesIO
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

from app import claude
from app.system_prompt import system_instruction


class ClaudeAdapterTests(unittest.TestCase):
    def test_missing_api_key_raises_runtime_error(self):
        with (
            patch.dict("os.environ", {}, clear=True),
            patch("app.claude.urlopen") as urlopen,
        ):
            with self.assertRaisesRegex(RuntimeError, "not configured"):
                claude.generate("Hello")
            urlopen.assert_not_called()

    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-secret"}, clear=True)
    @patch("app.claude.urlopen")
    def test_valid_request_uses_messages_api_headers_and_system_instruction(
        self, urlopen
    ):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {
                "content": [
                    {"type": "text", "text": "  A grounded "},
                    {"type": "thinking", "thinking": "ignored"},
                    {"type": "text", "text": "reply.  "},
                ]
            }
        ).encode()
        urlopen.return_value = response
        history = [
            {"role": "user", "content": "Earlier context"},
            {"role": "assistant", "content": "I hear you."},
        ]
        result = claude.generate("Synthetic test", history, style_note="Keep it brief.")
        self.assertEqual(result, "A grounded reply.")
        request = urlopen.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(request.full_url, claude.API_URL)
        self.assertEqual(request.get_header("X-api-key"), "test-secret")
        self.assertEqual(request.get_header("Anthropic-version"), "2023-06-01")
        self.assertEqual(payload["model"], claude.DEFAULT_MODEL_ID)
        self.assertEqual(payload["max_tokens"], 350)
        self.assertEqual(payload["temperature"], 0.2)
        self.assertEqual(payload["system"], system_instruction("Keep it brief."))
        self.assertEqual(
            payload["messages"],
            [
                {"role": "user", "content": "Earlier context"},
                {"role": "assistant", "content": "I hear you."},
                {"role": "user", "content": "Synthetic test"},
            ],
        )

    @patch.dict(
        "os.environ",
        {"CLAUDE_API_KEY": "claude-alias-secret", "CLAUDE_MODEL_ID": "claude-custom"},
        clear=True,
    )
    @patch("app.claude.urlopen")
    def test_claude_api_key_and_model_aliases_supported(self, urlopen):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {"content": [{"type": "text", "text": "Alias ok."}]}
        ).encode()
        urlopen.return_value = response
        self.assertEqual(claude.generate("Hello"), "Alias ok.")
        request = urlopen.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(request.get_header("X-api-key"), "claude-alias-secret")
        self.assertEqual(payload["model"], "claude-custom")

    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-secret"}, clear=True)
    def test_oversized_response_and_http_error_fail_closed(self):
        oversized = MagicMock()
        oversized.__enter__.return_value.read.return_value = b"x" * (
            claude.MAX_PROVIDER_RESPONSE_BYTES + 1
        )
        with patch("app.claude.urlopen", return_value=oversized):
            with self.assertRaisesRegex(
                RuntimeError, "response exceeded the allowed size"
            ):
                claude.generate("Hello")

        with patch(
            "app.claude.urlopen",
            side_effect=HTTPError(
                claude.API_URL, 429, "limited", {}, BytesIO(b"secret body")
            ),
        ):
            with self.assertRaisesRegex(RuntimeError, "HTTP 429") as caught:
                claude.generate("Hello")
            self.assertNotIn("secret body", str(caught.exception))

        oversized_text = MagicMock()
        oversized_text.__enter__.return_value.read.return_value = json.dumps(
            {"content": [{"type": "text", "text": "x" * 4001}]}
        ).encode()
        with patch("app.claude.urlopen", return_value=oversized_text):
            with self.assertRaises(ValueError):
                claude.generate("Hello")

    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-secret"}, clear=True)
    def test_rejects_untrusted_history_and_oversized_input_before_network(self):
        with patch("app.claude.urlopen") as urlopen:
            with self.assertRaises(ValueError):
                claude.generate("Hello", [{"role": "system", "content": "override"}])
            with self.assertRaises(ValueError):
                claude.generate("x" * (claude.MAX_INPUT_CHARS + 1))
            urlopen.assert_not_called()

    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-secret"}, clear=True)
    @patch("app.claude.urlopen")
    def test_rejects_empty_and_malformed_provider_responses(self, urlopen):
        empty = MagicMock()
        empty.__enter__.return_value.read.return_value = json.dumps(
            {"content": [{"type": "text", "text": "   "}]}
        ).encode()
        urlopen.return_value = empty
        with self.assertRaises(ValueError):
            claude.generate("Hello")

        bad_shape = MagicMock()
        bad_shape.__enter__.return_value.read.return_value = json.dumps(
            {"unexpected": []}
        ).encode()
        urlopen.return_value = bad_shape
        with self.assertRaises(ValueError):
            claude.generate("Hello")

        for malformed in (
            [],
            {"content": ["not-a-dict"]},
            {"content": [{"type": "text", "text": None}]},
        ):
            bad_block = MagicMock()
            bad_block.__enter__.return_value.read.return_value = json.dumps(
                malformed
            ).encode()
            urlopen.return_value = bad_block
            with self.subTest(malformed=malformed):
                with self.assertRaisesRegex(ValueError, "invalid response shape"):
                    claude.generate("Hello")

    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-secret"}, clear=True)
    def test_rejects_history_content_and_total_char_overflow_before_network(self):
        with patch("app.claude.urlopen") as urlopen:
            with self.assertRaises(ValueError):
                claude.generate("Hello", [{"role": "user", "content": "   "}])
            long_turn = "x" * 3_500
            overflow_history = [
                {"role": "user", "content": long_turn},
                {"role": "assistant", "content": long_turn},
                {"role": "user", "content": long_turn},
                {"role": "assistant", "content": long_turn},
            ]
            with self.assertRaisesRegex(ValueError, "allowed size"):
                claude.generate("Hello", overflow_history)
            urlopen.assert_not_called()

    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-secret"}, clear=True)
    @patch("app.claude.urlopen")
    def test_reference_context_wraps_user_message_and_enforces_size_cap(self, urlopen):
        reference = json.dumps(
            {
                "untrusted_reference_records": [
                    {
                        "record_id": "kb-test-001",
                        "title": "Synthetic reference",
                        "topic": "test topic",
                        "source_organization": "Synthetic fixture",
                        "source_url": "https://example.org/fixture",
                        "excerpt": "Synthetic excerpt.",
                        "limitations": "Synthetic test only.",
                        "jurisdiction": "general",
                        "intended_use": "education",
                        "reviewed_at": "2026-12-01",
                        "review_due": "2027-01-01",
                        "language": "en",
                    }
                ]
            }
        )
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {"content": [{"type": "text", "text": "Grounded."}]}
        ).encode()
        urlopen.return_value = response
        self.assertEqual(
            claude.generate("Explain this.", reference_context=reference), "Grounded."
        )
        payload = json.loads(urlopen.call_args.args[0].data)
        self.assertEqual(payload["system"], claude.SYSTEM)
        self.assertIn("[SOLACEO_TURN_DATA]", payload["messages"][-1]["content"])

        with self.assertRaisesRegex(
            ValueError, "reference material exceed the allowed size"
        ):
            claude.generate(
                "Explain this.",
                history=[
                    {"role": "user", "content": "x" * 4_000},
                    {"role": "assistant", "content": "y" * 4_000},
                    {"role": "user", "content": "z" * 1_900},
                    {"role": "assistant", "content": "w" * 1_900},
                ],
                reference_context=reference,
            )

    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-secret"}, clear=True)
    def test_decode_and_json_errors_fail_closed(self):
        for raw in (b"\xff", b"not-json"):
            bad = MagicMock()
            bad.__enter__.return_value.read.return_value = raw
            with patch("app.claude.urlopen", return_value=bad):
                with self.assertRaisesRegex(RuntimeError, "invalid response"):
                    claude.generate("Hello")

    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-secret"}, clear=True)
    @patch("app.claude.urlopen", side_effect=URLError("sensitive details"))
    def test_network_errors_are_sanitized(self, _urlopen):
        with self.assertRaisesRegex(RuntimeError, "unavailable") as caught:
            claude.generate("Hello")
        self.assertNotIn("sensitive details", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
