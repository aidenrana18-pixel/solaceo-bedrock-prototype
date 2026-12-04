"""Static regression contracts for the transcript-confirmed web and mobile clients.

These checks guard source architecture. They do not prove device/browser runtime
behavior, speech-recognition accuracy, or clinical safety.
"""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOBILE = (ROOT / "mobile" / "VoicePanel.tsx").read_text(encoding="utf-8")
APP = (ROOT / "mobile" / "App.tsx").read_text(encoding="utf-8")
CONFIG = (ROOT / "mobile" / "config.ts").read_text(encoding="utf-8")
WEB = (ROOT / "frontend" / "app.js").read_text(encoding="utf-8")
HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
SERVER = (ROOT / "app" / "local_server.py").read_text(encoding="utf-8")


class MobileVoiceContractTests(unittest.TestCase):
    def test_mobile_requires_on_device_recognition_and_explicit_review(self):
        self.assertIn("supportsOnDeviceRecognition()", MOBILE)
        self.assertIn("requiresOnDeviceRecognition: true", MOBILE)
        self.assertIn("setTranscriptDraft(words)", MOBILE)
        self.assertIn("setReview(true)", MOBILE)
        self.assertIn("Confirm &amp; send", MOBILE)
        self.assertIn("Nothing is sent until you confirm", MOBILE)

    def test_mobile_sends_confirmed_text_only_and_speaks_checked_reply(self):
        self.assertIn("postChatTurn(words, sessionId, locale)", MOBILE)
        self.assertIn("export async function postChatTurn", CONFIG)
        self.assertIn("Authorization: `Bearer ${accessToken}`", CONFIG)
        self.assertIn("history_signature", CONFIG)
        self.assertIn("SecureStore.setItemAsync", CONFIG)
        self.assertIn("Speech.speak(reply", MOBILE)
        self.assertIn("Speech.speak(reply", MOBILE)
        for forbidden in (
            "AudioRecorder",
            "realtimeInput",
            "new WebSocket",
            "inlineData",
            "GenerativeService",
        ):
            self.assertNotIn(forbidden, MOBILE)

    def test_mobile_reset_clears_shared_conversation_and_local_voice_resources(self):
        self.assertIn('"/api/mobile-reset"', APP)
        self.assertIn("setResetSignal((n) => n + 1)", APP)
        self.assertIn("cleanupLocal()", MOBILE)
        self.assertIn("ExpoSpeechRecognitionModule.abort()", MOBILE)
        self.assertIn("Speech.stop()", MOBILE)

    def test_mobile_cloud_token_is_secure_store_only_and_history_is_memory_only(self):
        self.assertIn("expo-secure-store", CONFIG)
        self.assertIn("CLOUD_TOKEN_KEY", CONFIG)
        self.assertIn("cloudSessions = new Map", CONFIG)
        self.assertNotIn("AsyncStorage", CONFIG)
        self.assertNotIn("EXPO_PUBLIC_SOLACEO_ACCESS_TOKEN", CONFIG)
        self.assertNotIn("EXPO_PUBLIC_SOLACEO_PREVIEW_TOKEN", CONFIG)
        self.assertIn('let runtimePreviewToken = "";', CONFIG)

    def test_mobile_preview_key_is_user_supplied_and_session_only(self):
        self.assertIn(
            "const [serverToken, setServerToken] = useState(initialConfig.previewToken)",
            APP,
        )
        self.assertIn("secureTextEntry", APP)
        self.assertIn("setPreviewConfig(serverUrl, serverToken)", APP)
        self.assertIn("runtimePreviewToken", CONFIG)
        self.assertIn('"X-Solaceo-Preview": runtimePreviewToken', CONFIG)
        self.assertNotIn("PREVIEW_TOKEN =", APP + MOBILE + CONFIG)
        self.assertNotIn("solaceo-private-device-preview-", APP + MOBILE + CONFIG)

    def test_mobile_text_and_voice_share_one_session(self):
        self.assertIn("useState(() => newSessionId())", APP)
        self.assertIn("sessionId={sessionId}", APP)
        self.assertIn("postChatTurn(words, sessionId, locale)", MOBILE)
        self.assertIn("clearCloudSession(sessionId)", APP)


class BrowserVoiceContractTests(unittest.TestCase):
    def test_browser_requires_transcript_confirmation(self):
        self.assertIn("reviewInput.value = words", WEB)
        self.assertIn("Confirm &amp; send", HTML)
        self.assertIn("reviewInput.value.trim()", WEB)
        self.assertIn("postJson('/api/voice-turn'", WEB)

    def test_browser_cloud_client_uses_memory_token_and_signed_session_bundle(self):
        client = (ROOT / "frontend" / "cloud-client.js").read_text(encoding="utf-8")
        self.assertIn("createCloudClient", client)
        self.assertIn('Authorization: "Bearer " + accessToken', client)
        self.assertIn("history_signature", client)
        self.assertIn("function reset()", client)
        self.assertIn("cloud-client.js", HTML)
        self.assertIn("cloudApiUrl", WEB)
        self.assertIn("saveCloudConnection", HTML)

    def test_browser_speaks_only_the_checked_text_reply(self):
        self.assertIn("new SpeechSynthesisUtterance(reply)", WEB)
        for forbidden in (
            "getUserMedia",
            "realtimeInput",
            "new WebSocket",
            "inlineData",
            "AudioContext",
        ):
            self.assertNotIn(forbidden, WEB)

    def test_browser_discloses_speech_recognition_service_processing(self):
        self.assertIn(
            "browser speech-recognition service may process microphone audio",
            HTML.lower(),
        )
        self.assertIn("Only the text you confirm is sent to Solaceo", HTML)


class ServerVoiceContractTests(unittest.TestCase):
    def test_live_audio_token_routes_are_not_exposed(self):
        self.assertNotIn('"/api/live-token"', SERVER)
        self.assertNotIn('"/api/mobile-live-token"', SERVER)
        self.assertNotIn("bidiGenerateContentSetup", SERVER)

    def test_chat_routes_share_existing_session_and_guarded_conversation(self):
        self.assertIn('"/api/chat"', SERVER)
        self.assertIn('"/api/chat-stream"', SERVER)
        self.assertIn('"/api/mobile-chat-stream"', SERVER)
        self.assertIn("def _handle_mobile_chat", SERVER)
        self.assertIn("self._handle_mobile_chat(path, payload)", SERVER)
        self.assertIn(
            'answer = conversation.reply(message, locale=payload.get("locale"))', SERVER
        )
        self.assertIn("return normalize_message(message)", SERVER)
        self.assertIn("HttpOnly; SameSite=Strict", SERVER)

    def test_voice_turn_uses_authoritative_conversation_pipeline(self):
        self.assertIn(
            'answer = conversation.reply(message, locale=payload.get("locale"))', SERVER
        )
        self.assertIn(
            "DEFAULT_PIPELINE.evaluate_output",
            (ROOT / "app" / "conversation.py").read_text(encoding="utf-8"),
        )


if __name__ == "__main__":
    unittest.main()
