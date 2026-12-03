"""HTTP integration tests for the migrated web and mobile chat routes."""
from __future__ import annotations

import json
import os
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Thread
from unittest.mock import patch

from app import local_server


class FakeConversation:
    instances = []

    def __init__(self):
        self.safety_status = "clear"
        self.messages = []
        self.__class__.instances.append(self)

    def preflight(self, message):
        from types import SimpleNamespace
        if self.safety_status == "active" or "kill myself" in message.lower():
            self.safety_status = "active"
            self.messages.extend([message, "Deterministic safety handoff."])
            return SimpleNamespace(allowed=False, response="Deterministic safety handoff.", category="self_harm")
        return SimpleNamespace(allowed=True, response=None, category=None)

    def reply(self, message):
        self.messages.append(message)
        if "kill myself" in message.lower():
            self.safety_status = "active"
            return "Deterministic safety handoff."
        return f"Guarded reply to: {message}"

    def reset(self):
        self.messages.clear()
        self.safety_status = "clear"


class LocalChatRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), local_server.Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self):
        FakeConversation.instances.clear()
        with local_server._sessions_lock:
            local_server._sessions.clear()
            local_server._mobile_sessions.clear()
            local_server._voice_history.clear()
            local_server._voice_safety.clear()
            local_server._local_state_index.clear()
        self.env = patch.dict(os.environ, {
            "SOLACEO_ALLOW_VOICE_INFERENCE": "1",
            "SOLACEO_MOBILE_PREVIEW_TOKEN": "unit-test-preview-token",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        self.conversation_patch = patch("app.local_server.Conversation", FakeConversation)
        self.conversation_patch.start()
        self.addCleanup(self.conversation_patch.stop)

    def test_root_serves_transferred_workspace_ui(self):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=3)
        conn.request("GET", "/")
        response = conn.getresponse()
        body = response.read().decode("utf-8")
        conn.close()
        self.assertEqual(response.status, 200)
        self.assertIn("Privacy &amp; boundaries", body)
        self.assertIn("SELF-GUIDED TOOLS", body)
        self.assertIn("voice-review-panel", body)
        self.assertIn("cloud-client.js", body)

    def test_cloud_client_script_is_served_by_local_preview(self):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=3)
        conn.request("GET", "/cloud-client.js")
        response = conn.getresponse()
        body = response.read().decode("utf-8")
        conn.close()
        self.assertEqual(response.status, 200)
        self.assertIn("createCloudClient", body)
        self.assertIn("Authorization", body)

    def post(self, path, payload, *, headers=None):
        body = json.dumps(payload).encode("utf-8")
        request_headers = {
            "Content-Type": "application/json",
            "Content-Length": str(len(body)),
            "Origin": "http://127.0.0.1:8765",
        }
        request_headers.update(headers or {})
        conn = HTTPConnection("127.0.0.1", self.port, timeout=3)
        conn.request("POST", path, body=body, headers=request_headers)
        response = conn.getresponse()
        data = response.read()
        response_headers = dict(response.getheaders())
        conn.close()
        return response.status, response_headers, data

    def test_web_chat_stream_sets_session_cookie_and_returns_guarded_event(self):
        status, headers, body = self.post("/api/chat-stream", {"message": "A synthetic test prompt"})
        self.assertEqual(status, 200)
        self.assertIn("text/event-stream", headers.get("Content-Type", ""))
        self.assertIn("HttpOnly", headers.get("Set-Cookie", ""))
        events = [json.loads(frame.split("data: ", 1)[1].strip())
                  for frame in body.decode("utf-8").strip().split("\n\n") if frame.startswith("data: ")]
        self.assertEqual(events[-1]["type"], "done")
        self.assertEqual(events[-1]["text"], "Guarded reply to: A synthetic test prompt")
        self.assertTrue(any(event["type"] == "delta" for event in events[:-1]))

    def test_web_handoff_persists_when_inference_is_disabled(self):
        with patch.dict(os.environ, {"SOLACEO_ALLOW_VOICE_INFERENCE": "0"}):
            first_status, first_headers, first_body = self.post(
                "/api/chat", {"message": "I want to kill myself"}
            )
            cookie = first_headers["Set-Cookie"].split(";", 1)[0]
            second_status, _, second_body = self.post(
                "/api/chat", {"message": "Can we discuss my biology class?"},
                headers={"Cookie": cookie},
            )
        self.assertEqual(first_status, 200)
        self.assertEqual(second_status, 200)
        self.assertEqual(json.loads(first_body)["safety_state"], "active")
        self.assertEqual(json.loads(second_body)["safety_state"], "active")
        self.assertEqual(json.loads(first_body)["reply"], json.loads(second_body)["reply"])

    def test_web_chat_and_voice_share_cookie_scoped_conversation(self):
        status, headers, body = self.post("/api/chat", {"message": "First turn"})
        self.assertEqual(status, 200)
        cookie = headers["Set-Cookie"].split(";", 1)[0]
        status2, _, body2 = self.post(
            "/api/chat", {"message": "Second turn"}, headers={"Cookie": cookie}
        )
        self.assertEqual(status2, 200)
        self.assertEqual(len(FakeConversation.instances), 1)
        self.assertEqual(FakeConversation.instances[0].messages, ["First turn", "Second turn"])
        self.assertEqual(json.loads(body2)["reply"], "Guarded reply to: Second turn")

    def test_mobile_safety_handoff_remains_available_when_model_inference_is_off(self):
        with patch.dict(os.environ, {"SOLACEO_ALLOW_VOICE_INFERENCE": "0"}):
            status, _, body = self.post(
                "/api/mobile-chat",
                {"message": "I want to kill myself", "session_id": "b" * 43},
                headers={"X-Solaceo-Preview": "unit-test-preview-token"},
            )
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["safety_state"], "active")
        self.assertEqual(data["reply"], "Deterministic safety handoff.")

    def test_mobile_safety_handoff_persists_across_disabled_inference_turns(self):
        headers = {"X-Solaceo-Preview": "unit-test-preview-token"}
        with patch.dict(os.environ, {"SOLACEO_ALLOW_VOICE_INFERENCE": "0"}):
            first_status, _, first_body = self.post(
                "/api/mobile-chat",
                {"message": "I want to kill myself", "session_id": "d" * 43},
                headers=headers,
            )
            second_status, _, second_body = self.post(
                "/api/mobile-chat",
                {"message": "Can we talk about my classes?", "session_id": "d" * 43},
                headers=headers,
            )
        self.assertEqual(first_status, 200)
        self.assertEqual(second_status, 200)
        self.assertEqual(json.loads(second_body)["safety_state"], "active")
        self.assertEqual(json.loads(second_body)["reply"], json.loads(first_body)["reply"])
        self.assertEqual(FakeConversation.instances[0].messages, [
            "I want to kill myself", "Deterministic safety handoff.",
            "Can we talk about my classes?", "Deterministic safety handoff.",
        ])

    def test_mobile_ordinary_chat_stays_disabled_without_inference_opt_in(self):
        with patch.dict(os.environ, {"SOLACEO_ALLOW_VOICE_INFERENCE": "0"}):
            status, _, body = self.post(
                "/api/mobile-chat",
                {"message": "Help me plan my study week", "session_id": "c" * 43},
                headers={"X-Solaceo-Preview": "unit-test-preview-token"},
            )
        self.assertEqual(status, 403)
        self.assertIn("AI inference is disabled", json.loads(body)["error"])

    def test_web_safety_handoff_stream_keeps_sse_contract_when_inference_is_off(self):
        with patch.dict(os.environ, {"SOLACEO_ALLOW_VOICE_INFERENCE": "0"}):
            status, headers, body = self.post(
                "/api/chat-stream", {"message": "I want to kill myself"}
            )
        self.assertEqual(status, 200)
        self.assertIn("text/event-stream", headers.get("Content-Type", ""))
        self.assertIn("HttpOnly", headers.get("Set-Cookie", ""))
        events = [json.loads(frame.split("data: ", 1)[1].strip())
                  for frame in body.decode("utf-8").strip().split("\n\n") if frame.startswith("data: ")]
        self.assertEqual(events[-1]["type"], "done")
        self.assertEqual(events[-1]["safety_state"], "active")

    def test_mobile_safety_handoff_stream_keeps_sse_contract_when_inference_is_off(self):
        with patch.dict(os.environ, {"SOLACEO_ALLOW_VOICE_INFERENCE": "0"}):
            status, headers, body = self.post(
                "/api/mobile-chat-stream",
                {"message": "I want to kill myself", "session_id": "e" * 43},
                headers={"X-Solaceo-Preview": "unit-test-preview-token"},
            )
        self.assertEqual(status, 200)
        self.assertIn("text/event-stream", headers.get("Content-Type", ""))
        events = [json.loads(frame.split("data: ", 1)[1].strip())
                  for frame in body.decode("utf-8").strip().split("\n\n") if frame.startswith("data: ")]
        self.assertEqual(events[-1]["type"], "done")
        self.assertEqual(events[-1]["safety_state"], "active")

    def test_mobile_chat_stream_uses_preview_token_and_session_id(self):
        status, headers, body = self.post(
            "/api/mobile-chat-stream",
            {"message": "Mobile synthetic prompt", "session_id": "a" * 43},
            headers={"X-Solaceo-Preview": "unit-test-preview-token"},
        )
        self.assertEqual(status, 200)
        self.assertIn("text/event-stream", headers.get("Content-Type", ""))
        events = [json.loads(frame.split("data: ", 1)[1].strip())
                  for frame in body.decode("utf-8").strip().split("\n\n") if frame.startswith("data: ")]
        self.assertEqual(events[-1]["type"], "done")
        self.assertEqual(events[-1]["text"], "Guarded reply to: Mobile synthetic prompt")
        self.assertTrue(any(event["type"] == "delta" for event in events[:-1]))


if __name__ == "__main__":
    unittest.main()
