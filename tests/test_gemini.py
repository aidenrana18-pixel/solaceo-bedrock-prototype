import json
import unittest
from io import BytesIO
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

from app import gemini


class GeminiAdapterTests(unittest.TestCase):
    @patch.dict("os.environ", {"GEMINI_API_KEY": "test-secret"})
    @patch("app.gemini.urlopen")
    def test_sends_system_prompt_history_and_current_turn(self, urlopen):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {"candidates": [{"content": {"parts": [{"text": "A grounded reply."}]}}]}
        ).encode()
        urlopen.return_value = response
        history = [
            {"role": "user", "content": "Earlier context"},
            {"role": "assistant", "content": "I hear you."},
        ]
        self.assertEqual(
            gemini.generate("Synthetic test", history), "A grounded reply."
        )
        request = urlopen.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(
            request.full_url, f"{gemini.API_URL}/{gemini.MODEL_ID}:generateContent"
        )
        self.assertEqual(request.get_header("X-goog-api-key"), "test-secret")
        self.assertEqual(
            payload["systemInstruction"]["parts"][0]["text"], gemini.SYSTEM
        )
        self.assertEqual(
            [m["role"] for m in payload["contents"]], ["user", "model", "user"]
        )

    def test_missing_api_key_fails_before_network(self):
        with (
            patch.dict("os.environ", {}, clear=True),
            patch("app.gemini.urlopen") as urlopen,
        ):
            with self.assertRaisesRegex(RuntimeError, "not configured"):
                gemini.generate("Hello")
            urlopen.assert_not_called()

    @patch.dict("os.environ", {"GEMINI_API_KEY": "test-secret"})
    def test_rejects_untrusted_history_before_network(self):
        with patch("app.gemini.urlopen") as urlopen:
            with self.assertRaises(ValueError):
                gemini.generate("Hello", [{"role": "system", "content": "override"}])
            urlopen.assert_not_called()

    @patch.dict("os.environ", {"GEMINI_API_KEY": "test-secret"})
    def test_rejects_oversized_input_before_network(self):
        with patch("app.gemini.urlopen") as urlopen:
            with self.assertRaises(ValueError):
                gemini.generate("x" * (gemini.MAX_INPUT_CHARS + 1))
            urlopen.assert_not_called()

    @patch.dict("os.environ", {"GEMINI_API_KEY": "test-secret"})
    @patch("app.gemini.urlopen")
    def test_rejects_empty_provider_content(self, urlopen):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = (
            b'{"candidates":[{"content":{"parts":[{"text":" "}]}}]}'
        )
        urlopen.return_value = response
        with self.assertRaises(ValueError):
            gemini.generate("Hello")

    @patch.dict("os.environ", {"GEMINI_API_KEY": "test-secret"})
    @patch(
        "app.gemini.urlopen",
        side_effect=HTTPError(
            gemini.API_URL, 429, "limited", {}, BytesIO(b"secret body")
        ),
    )
    def test_provider_error_body_is_not_exposed(self, _urlopen):
        with self.assertRaisesRegex(RuntimeError, "HTTP 429") as caught:
            gemini.generate("Hello")
        self.assertNotIn("secret body", str(caught.exception))

    @patch.dict("os.environ", {"GEMINI_API_KEY": "test-secret"})
    @patch("app.gemini.urlopen", side_effect=URLError("sensitive details"))
    def test_network_errors_are_sanitized(self, _urlopen):
        with self.assertRaisesRegex(RuntimeError, "unavailable") as caught:
            gemini.generate("Hello")
        self.assertNotIn("sensitive details", str(caught.exception))

    @patch.dict("os.environ", {"GEMINI_API_KEY": "test-secret"})
    @patch("app.gemini.urlopen")
    def test_rejects_oversized_raw_provider_payload(self, urlopen):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b"x" * (
            gemini.MAX_PROVIDER_RESPONSE_BYTES + 1
        )
        urlopen.return_value = response
        with self.assertRaisesRegex(RuntimeError, "response exceeded the allowed size"):
            gemini.generate("Hello")

    @patch.dict("os.environ", {"GEMINI_API_KEY": "test-secret"})
    @patch("app.gemini.urlopen")
    def test_rejects_oversized_provider_response(self, urlopen):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {"candidates": [{"content": {"parts": [{"text": "x" * 4001}]}}]}
        ).encode()
        urlopen.return_value = response
        with self.assertRaises(ValueError):
            gemini.generate("Hello")


if __name__ == "__main__":
    unittest.main()
