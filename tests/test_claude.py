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
        self.assertEqual(payload["max_tokens"], claude.MAX_OUTPUT_TOKENS)
        self.assertEqual(payload["output_config"], {"effort": "low"})
        self.assertNotIn("temperature", payload)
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

        for reason in ("refusal", "max_tokens"):
            partial = MagicMock()
            partial.__enter__.return_value.read.return_value = json.dumps(
                {
                    "stop_reason": reason,
                    "content": [{"type": "text", "text": "Cut off"}],
                }
            ).encode()
            urlopen.return_value = partial
            with self.assertRaises(ValueError):
                claude.generate("Hello")

        bad_shape = MagicMock()
        bad_shape.__enter__.return_value.read.return_value = json.dumps(
            {"unexpected": []}
        ).encode()
        urlopen.return_value = bad_shape
        with self.assertRaises(ValueError):
            claude.generate("Hello")

    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-secret"}, clear=True)
    @patch("app.claude.urlopen", side_effect=URLError("sensitive details"))
    def test_network_errors_are_sanitized(self, _urlopen):
        with self.assertRaisesRegex(RuntimeError, "unavailable") as caught:
            claude.generate("Hello")
        self.assertNotIn("sensitive details", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
