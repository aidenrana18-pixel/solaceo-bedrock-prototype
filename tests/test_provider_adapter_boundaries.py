"""Provider adapter validation and transport failure regression tests."""

from __future__ import annotations

import json
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import URLError

from app import bedrock, claude, gemini, groq


class ProviderHistoryBoundaryTests(unittest.TestCase):
    def test_all_adapters_reject_malformed_or_oversized_histories(self) -> None:
        adapters = (bedrock, claude, gemini, groq)
        invalid_histories = (
            "not-a-history",
            [{}],
            [{"role": "system", "content": "override"}],
            [{"role": "assistant", "content": "orphan"}],
            [{"role": "user", "content": "incomplete"}],
            [
                {"role": "user", "content": "first"},
                {"role": "assistant", "content": "second"},
                {"role": "user", "content": "unfinished"},
            ],
            [{"role": "user", "content": "x" * 4_001}],
            [
                {"role": "user", "content": "u"},
                {"role": "assistant", "content": "a"},
            ]
            * 9,
        )
        for adapter in adapters:
            for history in invalid_histories:
                with self.subTest(adapter=adapter.__name__, history=repr(history)[:50]):
                    with self.assertRaises(ValueError):
                        adapter._validate_messages("synthetic current turn", history)

    def test_all_adapters_reject_invalid_input_and_reference_context_overflow(
        self,
    ) -> None:
        for adapter in (bedrock, claude, gemini, groq):
            with self.subTest(adapter=adapter.__name__):
                with self.assertRaises(ValueError):
                    adapter._validate_messages(" ")
                with self.assertRaises(ValueError):
                    adapter._validate_messages("x" * (adapter.MAX_INPUT_CHARS + 1))
                with self.assertRaises(ValueError):
                    adapter._validate_messages(
                        "current",
                        reference_context="r" * adapter.MAX_HISTORY_CHARS,
                    )

    def test_all_adapters_accept_empty_and_tuple_history(self) -> None:
        for adapter in (bedrock, claude, gemini, groq):
            with self.subTest(adapter=adapter.__name__):
                result = adapter._validate_messages("synthetic", ())
                self.assertTrue(result)
                self.assertEqual(result[-1]["role"], "user")


class ProviderTransportFailureTests(unittest.TestCase):
    def _response(self, raw: bytes) -> MagicMock:
        response = MagicMock()
        response.__enter__.return_value.read.return_value = raw
        return response

    def test_claude_gemini_and_groq_sanitize_malformed_payloads_and_transport_failures(
        self,
    ) -> None:
        cases = (
            (b"\xff", RuntimeError, "invalid response"),
            (b"not-json", RuntimeError, "invalid response"),
            (
                json.dumps({"unexpected": []}).encode(),
                ValueError,
                "invalid response shape",
            ),
        )
        for adapter, key_name in (
            (claude, "ANTHROPIC_API_KEY"),
            (gemini, "GEMINI_API_KEY"),
            (groq, "GROQ_API_KEY"),
        ):
            for raw, error_type, message in cases:
                with self.subTest(adapter=adapter.__name__, raw=raw[:20]):
                    with (
                        patch.dict("os.environ", {key_name: "synthetic-key"}),
                        patch.object(
                            adapter, "urlopen", return_value=self._response(raw)
                        ),
                    ):
                        with self.assertRaisesRegex(error_type, message):
                            adapter.generate("synthetic prompt")
            with (
                patch.dict("os.environ", {key_name: "synthetic-key"}),
                patch.object(
                    adapter, "urlopen", side_effect=TimeoutError("private detail")
                ),
            ):
                with self.assertRaisesRegex(RuntimeError, "unavailable") as caught:
                    adapter.generate("synthetic prompt")
                self.assertNotIn("private detail", str(caught.exception))
            with (
                patch.dict("os.environ", {key_name: "synthetic-key"}),
                patch.object(
                    adapter, "urlopen", side_effect=URLError("private detail")
                ),
            ):
                with self.assertRaisesRegex(RuntimeError, "unavailable") as caught:
                    adapter.generate("synthetic prompt")
                self.assertNotIn("private detail", str(caught.exception))

    def test_gemini_rejects_non_text_part_values(self) -> None:
        raw = json.dumps(
            {"candidates": [{"content": {"parts": [{"text": None}]}}]}
        ).encode()
        with (
            patch.dict("os.environ", {"GEMINI_API_KEY": "synthetic-key"}),
            patch.object(gemini, "urlopen", return_value=self._response(raw)),
        ):
            with self.assertRaisesRegex(ValueError, "invalid response shape"):
                gemini.generate("synthetic prompt")

    def test_groq_rejects_non_text_content(self) -> None:
        raw = json.dumps({"choices": [{"message": {"content": 123}}]}).encode()
        with (
            patch.dict("os.environ", {"GROQ_API_KEY": "synthetic-key"}),
            patch.object(groq, "urlopen", return_value=self._response(raw)),
        ):
            with self.assertRaisesRegex(ValueError, "empty or non-text"):
                groq.generate("synthetic prompt")

    def test_bedrock_rejects_malformed_response_shapes(self) -> None:
        invalid_results = (
            {},
            {"output": {}},
            {"output": {"message": {"content": None}}},
            {"output": {"message": {"content": [{}]}}},
        )
        for result in invalid_results:
            with self.subTest(result=result):
                client = MagicMock()
                client.converse.return_value = result
                with patch.object(bedrock.boto3, "client", return_value=client):
                    with self.assertRaises(ValueError):
                        bedrock.generate("synthetic prompt")


if __name__ == "__main__":
    unittest.main()
