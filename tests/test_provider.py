import os
import unittest
from unittest.mock import patch

from app import provider


class ProviderBoundaryTests(unittest.TestCase):
    def test_default_provider_is_gemini(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(provider.selected_provider(), "gemini")

    def test_provider_name_is_case_and_whitespace_normalized(self):
        with patch.dict(os.environ, {"SOLACEO_PROVIDER": " GROQ "}):
            self.assertEqual(provider.selected_provider(), "groq")

    def test_unknown_provider_fails_closed(self):
        with (
            patch.dict(os.environ, {"SOLACEO_PROVIDER": "unknown"}),
            self.assertRaisesRegex(RuntimeError, "Unsupported"),
        ):
            provider.generate("synthetic test")

    def test_bedrock_adapter_is_selected_without_fallback(self):
        with (
            patch.dict(os.environ, {"SOLACEO_PROVIDER": "bedrock"}),
            patch("app.bedrock.generate", return_value="ok") as bedrock,
        ):
            self.assertEqual(provider.generate("hello", history=[]), "ok")
            bedrock.assert_called_once_with("hello", history=[])

    def test_gemini_adapter_is_selected_without_fallback(self):
        with (
            patch.dict(os.environ, {"SOLACEO_PROVIDER": "gemini"}),
            patch("app.gemini.generate", return_value="ok") as gemini,
        ):
            self.assertEqual(provider.generate("hello"), "ok")
            gemini.assert_called_once_with("hello", history=None)

    def test_reference_context_is_forwarded_only_when_present(self):
        reference = '{"untrusted_reference_records":[{"record_id":"kb-001"}]}'
        with (
            patch.dict(os.environ, {"SOLACEO_PROVIDER": "gemini"}),
            patch("app.gemini.generate", return_value="ok") as gemini,
        ):
            self.assertEqual(
                provider.generate("hello", reference_context=reference), "ok"
            )
            gemini.assert_called_once_with(
                "hello", history=None, reference_context=reference
            )

    def test_groq_adapter_is_selected_without_fallback(self):
        with (
            patch.dict(os.environ, {"SOLACEO_PROVIDER": "groq"}),
            patch("app.groq.generate", return_value="ok") as groq,
        ):
            self.assertEqual(provider.generate("hello", history=[]), "ok")
            groq.assert_called_once_with("hello", history=[])

    def test_claude_adapter_is_selected_without_fallback(self):
        with (
            patch.dict(os.environ, {"SOLACEO_PROVIDER": "claude"}),
            patch("app.claude.generate", return_value="ok") as claude,
        ):
            self.assertEqual(provider.generate("hello", history=[]), "ok")
            claude.assert_called_once_with("hello", history=[])

    def test_anthropic_alias_normalizes_to_claude(self):
        with patch.dict(os.environ, {"SOLACEO_PROVIDER": "Anthropic"}):
            self.assertEqual(provider.selected_provider(), "claude")


if __name__ == "__main__":
    unittest.main()
