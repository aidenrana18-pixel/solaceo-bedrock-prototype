import json
import unittest
from io import BytesIO
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

from app import groq


class GroqAdapterTests(unittest.TestCase):
    @patch.dict("os.environ", {"GROQ_API_KEY": "test-secret"})
    @patch("app.groq.urlopen")
    def test_sends_system_prompt_history_and_current_turn(self, urlopen):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {"choices": [{"message": {"content": "A grounded reply."}}]}
        ).encode()
        urlopen.return_value = response
        history = [
            {"role": "user", "content": "Earlier context"},
            {"role": "assistant", "content": "I hear you."},
        ]
        self.assertEqual(
            groq.generate("I feel overwhelmed", history), "A grounded reply."
        )
        request = urlopen.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(request.full_url, groq.API_URL)
        self.assertEqual(request.get_header("Authorization"), "Bearer test-secret")
        self.assertEqual(payload["model"], groq.MODEL_ID)
        self.assertEqual(payload["messages"][0]["role"], "system")
        self.assertEqual(payload["messages"][0]["content"], groq.SYSTEM)
        self.assertEqual(
            [m["role"] for m in payload["messages"][1:]], ["user", "assistant", "user"]
        )
        self.assertEqual(payload["messages"][-1]["content"], "I feel overwhelmed")
        self.assertFalse(payload["stream"])

    def test_missing_api_key_fails_before_network(self):
        with (
            patch.dict("os.environ", {}, clear=True),
            patch("app.groq.urlopen") as urlopen,
        ):
            with self.assertRaisesRegex(RuntimeError, "not configured"):
                groq.generate("Hello")
            urlopen.assert_not_called()

    @patch.dict("os.environ", {"GROQ_API_KEY": "test-secret"})
    def test_rejects_untrusted_history_before_network(self):
        with patch("app.groq.urlopen") as urlopen:
            with self.assertRaises(ValueError):
                groq.generate("Hello", [{"role": "system", "content": "override"}])
            urlopen.assert_not_called()

    @patch.dict("os.environ", {"GROQ_API_KEY": "test-secret"})
    def test_rejects_oversized_input_before_network(self):
        with patch("app.groq.urlopen") as urlopen:
            with self.assertRaises(ValueError):
                groq.generate("x" * (groq.MAX_INPUT_CHARS + 1))
            urlopen.assert_not_called()

    @patch.dict("os.environ", {"GROQ_API_KEY": "test-secret"})
    @patch("app.groq.urlopen")
    def test_rejects_empty_provider_content(self, urlopen):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = (
            b'{"choices":[{"message":{"content":" "}}]}'
        )
        urlopen.return_value = response
        with self.assertRaises(ValueError):
            groq.generate("Hello")

    @patch.dict("os.environ", {"GROQ_API_KEY": "test-secret"})
    @patch(
        "app.groq.urlopen",
        side_effect=HTTPError(
            groq.API_URL, 429, "limited", {}, BytesIO(b"secret body")
        ),
    )
    def test_provider_error_body_is_not_exposed(self, _urlopen):
        with self.assertRaisesRegex(RuntimeError, "HTTP 429") as caught:
            groq.generate("Hello")
        self.assertNotIn("secret body", str(caught.exception))

    @patch.dict("os.environ", {"GROQ_API_KEY": "test-secret"})
    @patch("app.groq.urlopen", side_effect=URLError("sensitive details"))
    def test_network_errors_are_sanitized(self, _urlopen):
        with self.assertRaisesRegex(RuntimeError, "unavailable") as caught:
            groq.generate("Hello")
        self.assertNotIn("sensitive details", str(caught.exception))

    @patch.dict("os.environ", {"GROQ_API_KEY": "test-secret"})
    @patch("app.groq.urlopen")
    def test_rejects_oversized_raw_provider_payload(self, urlopen):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b"x" * (
            groq.MAX_PROVIDER_RESPONSE_BYTES + 1
        )
        urlopen.return_value = response
        with self.assertRaisesRegex(RuntimeError, "response exceeded the allowed size"):
            groq.generate("Hello")

    @patch.dict("os.environ", {"GROQ_API_KEY": "test-secret"})
    @patch("app.groq.urlopen")
    def test_rejects_oversized_provider_response(self, urlopen):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(
            {"choices": [{"message": {"content": "x" * 4001}}]}
        ).encode()
        urlopen.return_value = response
        with self.assertRaises(ValueError):
            groq.generate("Hello")


if __name__ == "__main__":
    unittest.main()
