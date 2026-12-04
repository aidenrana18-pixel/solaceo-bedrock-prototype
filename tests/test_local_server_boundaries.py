"""Focused branch tests for local HTTP authorization and failure paths."""

from __future__ import annotations

import os
import unittest
from email.message import Message
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app import local_server
from app.local_state import LocalStateCapacityError, LocalStateIndex


class LocalServerBoundaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.handler = object.__new__(local_server.Handler)
        self.handler.headers = Message()
        self.handler.client_address = ("127.0.0.1", 12345)
        self.handler._send = Mock()
        self.original = (
            local_server._sessions,
            local_server._mobile_sessions,
            local_server._voice_history,
            local_server._voice_safety,
            local_server._local_state_index,
        )
        local_server._sessions = {}
        local_server._mobile_sessions = {}
        local_server._voice_history = {}
        local_server._voice_safety = {}
        local_server._local_state_index = LocalStateIndex(
            idle_ttl=900, absolute_ttl=7200, max_entries=120
        )

    def tearDown(self) -> None:
        (
            local_server._sessions,
            local_server._mobile_sessions,
            local_server._voice_history,
            local_server._voice_safety,
            local_server._local_state_index,
        ) = self.original

    def test_non_loopback_get_is_rejected(self) -> None:
        self.handler.client_address = ("192.0.2.10", 12345)
        local_server.Handler.do_GET(self.handler)
        self.handler._send.assert_called_once_with(
            403, {"error": "Loopback access only."}
        )

    def test_mobile_route_rejects_disallowed_origin_before_token_check(self) -> None:
        self.handler.headers["Origin"] = "https://attacker.example"
        self.assertFalse(
            local_server.Handler._authorize_post(self.handler, "/api/mobile-chat", True)
        )
        self.handler._send.assert_called_once_with(
            403, {"error": "Origin not allowed."}
        )

    def test_non_loopback_peer_requires_private_peer_and_preview_token(self) -> None:
        self.handler.client_address = ("203.0.113.10", 12345)
        self.handler.headers["Origin"] = "http://127.0.0.1:8765"
        with patch.dict(os.environ, {"SOLACEO_MOBILE_PREVIEW_TOKEN": "expected-token"}):
            self.assertFalse(
                local_server.Handler._authorize_post(
                    self.handler, "/api/mobile-chat", True
                )
            )
        self.handler._send.assert_called_once_with(
            403, {"error": "Local preview access only."}
        )

    def test_request_framing_rejects_transfer_encoding_and_duplicate_lengths(
        self,
    ) -> None:
        self.handler.headers["Content-Type"] = "application/json"
        self.handler.headers["Content-Length"] = "2"
        self.handler.headers["Transfer-Encoding"] = "chunked"
        self.assertIsNone(local_server.Handler._read_json_payload(self.handler))
        self.handler._send.assert_called_once_with(
            400, {"error": "Invalid request framing."}
        )

        self.handler._send.reset_mock()
        self.handler.headers = Message()
        self.handler.headers["Content-Type"] = "application/json"
        self.handler.headers["Content-Length"] = "2"
        self.handler.headers["Content-Length"] = "2"
        self.assertIsNone(local_server.Handler._read_json_payload(self.handler))
        self.handler._send.assert_called_once_with(
            400, {"error": "Invalid request framing."}
        )

    def test_invalid_mobile_voice_session_is_rejected(self) -> None:
        self.assertIsNone(
            local_server.Handler._mobile_voice_session_token(
                self.handler, {"session_id": "bad"}
            )
        )
        self.handler._send.assert_called_once_with(
            400, {"error": "A valid temporary voice session is required."}
        )

    def test_mobile_session_capacity_failure_returns_503(self) -> None:
        with patch(
            "app.local_server._touch_local_state",
            side_effect=LocalStateCapacityError("full"),
        ):
            self.assertIsNone(
                local_server.Handler._mobile_conversation(self.handler, "x" * 43)
            )
        self.assertEqual(self.handler._send.call_args.args[0], 503)

    def test_mobile_session_map_capacity_failure_returns_503(self) -> None:
        local_server._mobile_sessions = {
            f"{index:043d}": object() for index in range(20)
        }
        with patch("app.local_server._touch_local_state"):
            self.assertIsNone(
                local_server.Handler._mobile_conversation(self.handler, "z" * 43)
            )
        self.assertEqual(self.handler._send.call_args.args[0], 503)

    def test_mobile_message_rejects_missing_long_and_un_normalizable_text(self) -> None:
        self.assertIsNone(local_server.Handler._mobile_message(self.handler, {}))
        self.assertEqual(self.handler._send.call_args.args[0], 400)

        self.handler._send.reset_mock()
        self.assertIsNone(
            local_server.Handler._mobile_message(
                self.handler, {"message": "x" * (local_server.MAX_MESSAGE + 1)}
            )
        )
        self.assertEqual(self.handler._send.call_args.args[0], 413)

        self.handler._send.reset_mock()
        with patch(
            "app.local_server.normalize_message", side_effect=ValueError("invalid")
        ):
            self.assertIsNone(
                local_server.Handler._mobile_message(
                    self.handler, {"message": "synthetic"}
                )
            )
        self.handler._send.assert_called_once_with(
            400, {"error": "Provide a valid text message."}
        )

    def test_mobile_chat_stops_when_session_cannot_be_created(self) -> None:
        with patch("app.local_server.Handler._mobile_conversation", return_value=None):
            local_server.Handler._handle_mobile_chat(
                self.handler,
                "/api/mobile-chat",
                {"session_id": "a" * 43, "message": "synthetic"},
            )
        self.handler._send.assert_not_called()

    def test_voice_precheck_rejects_invalid_transcript_and_hands_off(self) -> None:
        local_server.Handler._handle_voice_precheck(
            self.handler, {"message": " "}, "s" * 43
        )
        self.assertEqual(self.handler._send.call_args.args[0], 400)

        self.handler._send.reset_mock()
        decision = SimpleNamespace(allowed=False, response=None, category="self_harm")
        with patch(
            "app.local_server.DEFAULT_PIPELINE.evaluate_input",
            return_value=decision,
        ):
            local_server.Handler._handle_voice_precheck(
                self.handler, {"message": "synthetic transcript"}, "s" * 43
            )
        self.assertEqual(self.handler._send.call_args.args[0], 200)
        self.assertFalse(self.handler._send.call_args.args[1]["allowed"])
        self.assertEqual(self.handler._send.call_args.args[1]["category"], "self_harm")

    def test_browser_chat_rejects_missing_and_oversized_messages(self) -> None:
        conversation = Mock()
        local_server.Handler._handle_browser_chat(
            self.handler, "/api/chat", {}, "t" * 43, conversation
        )
        self.assertEqual(self.handler._send.call_args.args[0], 400)

        self.handler._send.reset_mock()
        local_server.Handler._handle_browser_chat(
            self.handler,
            "/api/chat",
            {"message": "x" * (local_server.MAX_MESSAGE + 1)},
            "t" * 43,
            conversation,
        )
        self.assertEqual(self.handler._send.call_args.args[0], 413)
        conversation.reply.assert_not_called()

    def test_browser_chat_refuses_ordinary_inference_when_disabled(self) -> None:
        conversation = Mock()
        conversation.preflight.return_value = SimpleNamespace(
            allowed=True, response=None, category=None
        )
        with patch.dict(os.environ, {"SOLACEO_ALLOW_VOICE_INFERENCE": "0"}):
            local_server.Handler._handle_browser_chat(
                self.handler,
                "/api/chat",
                {"message": "synthetic prompt"},
                "t" * 43,
                conversation,
            )
        self.assertEqual(self.handler._send.call_args.args[0], 403)
        conversation.reply.assert_not_called()

    def test_voice_reset_route_dispatch_false_for_other_paths(self) -> None:
        self.assertFalse(
            local_server.Handler._handle_mobile_voice_reset(
                self.handler, "/api/mobile-chat", "v" * 43
            )
        )

    def test_main_binds_configured_host_and_serves(self) -> None:
        server = Mock()
        with (
            patch.dict(os.environ, {"SOLACEO_MOBILE_BIND": "127.0.0.1"}),
            patch("app.local_server.SolaceoHTTPServer", return_value=server) as factory,
            patch("builtins.print"),
        ):
            local_server.main()
        factory.assert_called_once_with(
            ("127.0.0.1", local_server.PORT), local_server.Handler
        )
        server.serve_forever.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
