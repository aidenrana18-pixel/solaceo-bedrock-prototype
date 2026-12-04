"""Loopback-only local API for Solaceo's transcript-confirmed voice research preview.

Voice requests send only user-reviewed text through the ordinary conversation
pipeline. Generated speech is synthesized locally from the guarded text reply.
Raw microphone audio is not forwarded to the model provider.
"""

from __future__ import annotations

import json
import mimetypes
import os
import secrets
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import RLock
from urllib.parse import urlparse

from .conversation import Conversation
from .input_validation import normalize_message
from .local_state import LocalStateCapacityError, LocalStateIndex
from .request_validation import RequestValidationError, decode_request_body
from .safety_pipeline import DEFAULT_PIPELINE
from .safety_state import SafetyState

HOST = "127.0.0.1"
PORT = 8765
MAX_BODY = 8_000
MAX_MESSAGE = 4_000
ALLOWED_BROWSER_ORIGINS = frozenset(
    {
        "http://127.0.0.1:8765",
        "http://localhost:8765",
    }
)


def _allowed_browser_origin(origin: str | None) -> bool:
    return isinstance(origin, str) and origin in ALLOWED_BROWSER_ORIGINS


def _read_session_cookie(cookie_header: str) -> str | None:
    matches = []
    for part in (cookie_header or "").split(";"):
        name, separator, value = part.strip().partition("=")
        if separator and name == "solaceo_session":
            matches.append(value)
    if len(matches) > 1:
        raise ValueError("Duplicate session cookies")
    if not matches:
        return None
    token = matches[0]
    if len(token) != 43 or any(
        char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
        for char in token
    ):
        raise ValueError("Malformed session cookie")
    return token


_sessions: dict[str, Conversation] = {}
_sessions_lock = RLock()
_voice_history: dict[str, deque] = {}
_voice_safety: dict[str, SafetyState] = {}
_mobile_sessions: dict[str, Conversation] = {}
_local_state_index = LocalStateIndex(idle_ttl=900, absolute_ttl=7200, max_entries=120)


def _drop_local_maps(key: str) -> None:
    _sessions.pop(key, None)
    _voice_history.pop(key, None)
    _voice_safety.pop(key, None)
    _mobile_sessions.pop(key, None)


def _forget_local_state(key: str) -> None:
    _drop_local_maps(key)
    _local_state_index.remove(key)


def _safe_sse_frames(answer: str, safety_state: str) -> bytes:
    if safety_state == "active":
        events = [{"type": "done", "text": answer, "safety_state": safety_state}]
    else:
        events = [
            {"type": "delta", "text": chunk}
            for chunk in DEFAULT_PIPELINE.safe_chunks(answer)
        ]
        events.append({"type": "done", "text": answer, "safety_state": safety_state})
    return b"".join(
        f"data: {json.dumps(event, ensure_ascii=False)}\n\n".encode()
        for event in events
    )


def _reset_mobile_voice_session(session_id: str) -> None:
    if (
        not isinstance(session_id, str)
        or len(session_id) != 43
        or not session_id.replace("-", "").replace("_", "").isalnum()
    ):
        raise ValueError("A valid temporary voice session is required.")
    with _sessions_lock:
        _forget_local_state(session_id)


def _touch_local_state(key: str) -> None:
    expired = _local_state_index.touch(key)
    for expired_key in expired:
        # touch() may already have re-created the current key after expiry.
        _drop_local_maps(expired_key)


def _session(token: str) -> Conversation:
    with _sessions_lock:
        try:
            _touch_local_state(token)
        except LocalStateCapacityError as exc:
            raise RuntimeError("Local session capacity reached") from exc
        if token not in _sessions:
            if len(_sessions) >= 100:
                # Fail closed instead of evicting a session with active safety state.
                raise RuntimeError("Local session capacity reached")
            _sessions[token] = Conversation()
        return _sessions[token]


class Handler(BaseHTTPRequestHandler):
    server_version = "SolaceoLocal/0.1"

    def log_message(self, *_args):
        # Never write request content, identifiers, or headers to terminal logs.
        return

    def _send(self, status: int, payload: dict, token: str | None = None):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
        )
        request_origin = self.headers.get("Origin") or ""
        if _allowed_browser_origin(request_origin):
            self.send_header("Access-Control-Allow-Origin", request_origin)
            self.send_header("Vary", "Origin")
        if token:
            self.send_header(
                "Set-Cookie",
                f"solaceo_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=7200",
            )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.client_address[0] not in ("127.0.0.1", "::1"):
            self._send(403, {"error": "Loopback access only."})
            return
        path = urlparse(self.path).path
        allowed = {
            "/": "index.html",
            "/index.html": "index.html",
            "/app.js": "app.js",
            "/cloud-client.js": "cloud-client.js",
            "/styles.css": "styles.css",
        }
        name = allowed.get(path)
        if not name:
            self._send(404, {"error": "Not found."})
            return
        root = Path(__file__).resolve().parent.parent / "frontend"
        target = root / name
        data = target.read_bytes()
        self.send_response(200)
        content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
        self.send_header(
            "Content-Type",
            content_type
            + (
                "; charset=utf-8"
                if content_type.startswith("text/") or "javascript" in content_type
                else ""
            ),
        )
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        origin = self.headers.get("Origin") or ""
        if not _allowed_browser_origin(origin):
            self._send(403, {"error": "Origin not allowed."})
            return
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Credentials", "true")
        self.send_header("Vary", "Origin")
        self.end_headers()

    def do_POST(self):
        origin = self.headers.get("Origin")
        path = urlparse(self.path).path
        mobile_path = path in (
            "/api/mobile-chat",
            "/api/mobile-chat-stream",
            "/api/mobile-reset",
            "/api/mobile-voice-precheck",
            "/api/mobile-voice-output-check",
            "/api/mobile-voice-reset",
        )
        if mobile_path:
            if origin and not _allowed_browser_origin(origin):
                self._send(403, {"error": "Origin not allowed."})
                return
        elif not _allowed_browser_origin(origin):
            # Browser endpoints require an explicit same-origin allowlisted Origin.
            # Native preview routes use their separate private-preview credential.
            self._send(403, {"error": "Origin not allowed."})
            return
        if path not in (
            "/api/chat",
            "/api/chat-stream",
            "/api/voice-turn",
            "/api/voice-reset",
            "/api/voice-precheck",
            "/api/voice-output-check",
            "/api/mobile-chat",
            "/api/mobile-chat-stream",
            "/api/mobile-reset",
            "/api/mobile-voice-precheck",
            "/api/mobile-voice-output-check",
            "/api/mobile-voice-reset",
        ):
            self._send(404, {"error": "Not found."})
            return
        if self.client_address[0] not in ("127.0.0.1", "::1"):
            import ipaddress

            expected = os.getenv("SOLACEO_MOBILE_PREVIEW_TOKEN", "").strip()
            supplied = self.headers.get("X-Solaceo-Preview", "")
            try:
                private_peer = ipaddress.ip_address(self.client_address[0]).is_private
            except ValueError:
                private_peer = False
            if not (
                mobile_path
                and expected
                and private_peer
                and secrets.compare_digest(supplied, expected)
            ):
                self._send(403, {"error": "Local preview access only."})
                return
        if mobile_path:
            expected = os.getenv("SOLACEO_MOBILE_PREVIEW_TOKEN", "").strip()
            supplied = self.headers.get("X-Solaceo-Preview", "")
            if not expected or not secrets.compare_digest(supplied, expected):
                self._send(
                    403, {"error": "This private device preview is not authorized."}
                )
                return
        content_lengths = self.headers.get_all("Content-Length", [])
        if (
            len(content_lengths) != 1
            or self.headers.get("Transfer-Encoding") is not None
        ):
            self._send(400, {"error": "Invalid request framing."})
            return
        if self.headers.get_content_type() != "application/json":
            self._send(415, {"error": "Content-Type must be application/json."})
            return
        try:
            length = int(content_lengths[0])
        except ValueError:
            self._send(400, {"error": "Invalid request."})
            return
        if length < 1 or length > MAX_BODY:
            self._send(413, {"error": "Request size is invalid."})
            return
        try:
            payload = decode_request_body({"body": self.rfile.read(length)})
        except RequestValidationError as exc:
            self._send(exc.status_code, {"error": exc.public_message})
            return
        token = None
        if not mobile_path:
            try:
                token = _read_session_cookie(self.headers.get("Cookie", ""))
            except ValueError:
                self._send(400, {"error": "Invalid session cookie."})
                return
        if not token:
            token = secrets.token_urlsafe(32)
        if path in (
            "/api/mobile-voice-precheck",
            "/api/mobile-voice-output-check",
            "/api/mobile-voice-reset",
        ):
            mobile_voice_session = payload.get("session_id")
            if (
                not isinstance(mobile_voice_session, str)
                or len(mobile_voice_session) != 43
                or not mobile_voice_session.replace("-", "").replace("_", "").isalnum()
            ):
                self._send(
                    400, {"error": "A valid temporary voice session is required."}
                )
                return
            token = mobile_voice_session
            if path == "/api/mobile-voice-reset":
                _reset_mobile_voice_session(token)
                self._send(200, {"ok": True})
                return
        try:
            if path in (
                "/api/mobile-chat",
                "/api/mobile-chat-stream",
                "/api/mobile-reset",
            ):
                session_id = payload.get("session_id")
                if (
                    not isinstance(session_id, str)
                    or not (16 <= len(session_id) <= 80)
                    or not session_id.replace("-", "").replace("_", "").isalnum()
                ):
                    self._send(
                        400, {"error": "A valid temporary device session is required."}
                    )
                    return
                with _sessions_lock:
                    try:
                        _touch_local_state(session_id)
                    except LocalStateCapacityError:
                        self._send(
                            503,
                            {
                                "error": "The local preview has reached its temporary session limit. Try again after an existing session expires."
                            },
                        )
                        return
                    if session_id not in _mobile_sessions:
                        if len(_mobile_sessions) >= 20:
                            self._send(
                                503,
                                {
                                    "error": "The local preview has reached its temporary session limit. Try again after an existing session expires."
                                },
                            )
                            return
                        _mobile_sessions[session_id] = Conversation()
                    mobile_conversation = _mobile_sessions[session_id]
                if path == "/api/mobile-reset":
                    with _sessions_lock:
                        mobile_conversation.reset()
                        _forget_local_state(session_id)
                    self._send(200, {"ok": True})
                    return
                message = payload.get("message")
                if not isinstance(message, str) or not message.strip():
                    self._send(400, {"error": "Please enter a test message."})
                    return
                if len(message) > MAX_MESSAGE:
                    self._send(
                        413, {"error": "That message is too long. Please shorten it."}
                    )
                    return
                try:
                    message = normalize_message(message)
                except ValueError:
                    self._send(400, {"error": "Provide a valid text message."})
                    return
                inference_enabled = (
                    os.getenv("SOLACEO_ALLOW_VOICE_INFERENCE", "0").strip() == "1"
                )
                if not inference_enabled:
                    decision = mobile_conversation.preflight(message)
                    if not decision.allowed:
                        answer = (
                            decision.response
                            or "I want to check your safety before continuing."
                        )
                        if path == "/api/mobile-chat-stream":
                            frame = _safe_sse_frames(
                                answer, mobile_conversation.safety_status
                            )
                            self.send_response(200)
                            self.send_header(
                                "Content-Type", "text/event-stream; charset=utf-8"
                            )
                            self.send_header("Cache-Control", "no-store")
                            self.send_header("X-Content-Type-Options", "nosniff")
                            self.send_header("Content-Length", str(len(frame)))
                            self.end_headers()
                            self.wfile.write(frame)
                            self.wfile.flush()
                        else:
                            self._send(
                                200,
                                {
                                    "reply": answer,
                                    "safety_state": mobile_conversation.safety_status,
                                    "category": decision.category,
                                },
                            )
                        return
                    self._send(
                        403, {"error": "AI inference is disabled in local settings."}
                    )
                    return
                answer = mobile_conversation.reply(message)
                if path == "/api/mobile-chat-stream":
                    frame = _safe_sse_frames(answer, mobile_conversation.safety_status)
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("Content-Length", str(len(frame)))
                    self.end_headers()
                    self.wfile.write(frame)
                    self.wfile.flush()
                else:
                    self._send(
                        200,
                        {
                            "reply": answer,
                            "safety_state": mobile_conversation.safety_status,
                        },
                    )
                return
            conversation = _session(token)
            if path in ("/api/voice-precheck", "/api/mobile-voice-precheck"):
                message = payload.get("message")
                if (
                    not isinstance(message, str)
                    or not message.strip()
                    or len(message) > MAX_MESSAGE
                ):
                    self._send(
                        400, {"error": "A valid speech transcript is required."}, token
                    )
                    return
                history = _voice_history.setdefault(token, deque(maxlen=16))
                state = _voice_safety.setdefault(token, SafetyState())
                decision = DEFAULT_PIPELINE.evaluate_input(
                    message.strip(),
                    user_turns=list(history) + [message.strip()],
                    state=state,
                )
                if not decision.allowed:
                    answer = (
                        decision.response
                        or state.response()
                        or "I want to check your safety before continuing."
                    )
                    self._send(
                        200,
                        {
                            "allowed": False,
                            "reply": answer,
                            "safety_state": state.status,
                            "category": decision.category,
                        },
                        token,
                    )
                else:
                    history.append(message.strip())
                    self._send(
                        200, {"allowed": True, "safety_state": state.status}, token
                    )
                return
            if path in ("/api/voice-output-check", "/api/mobile-voice-output-check"):
                candidate = payload.get("text")
                if not isinstance(candidate, str) or not candidate.strip():
                    self._send(
                        400,
                        {"error": "A valid text response is required."},
                        token,
                    )
                    return
                if len(candidate) > MAX_MESSAGE:
                    self._send(413, {"error": "Text response is too long."}, token)
                    return
                assessment = DEFAULT_PIPELINE.assess_output(candidate)
                self._send(
                    200,
                    {
                        "allowed": assessment.allowed,
                        "text": assessment.text if assessment.allowed else None,
                    },
                    token,
                )
                return
            if path == "/api/voice-reset":
                with _sessions_lock:
                    conversation.reset()
                    _forget_local_state(token)
                self._send(200, {"ok": True}, token)
                return
            message = payload.get("message")
            if not isinstance(message, str) or not message.strip():
                self._send(400, {"error": "Please speak a message first."}, token)
                return
            message = message.strip()
            if len(message) > MAX_MESSAGE:
                self._send(
                    413,
                    {"error": "That message is too long. Please shorten it."},
                    token,
                )
                return
            # Explicit local opt-in is required before any external model call.
            # The deterministic preflight also persists a handoff when inference is disabled.
            if os.getenv("SOLACEO_ALLOW_VOICE_INFERENCE", "0").strip() != "1":
                decision = conversation.preflight(message)
                if not decision.allowed:
                    answer = (
                        decision.response
                        or "I want to check your safety before continuing."
                    )
                    if path == "/api/chat-stream":
                        frame = _safe_sse_frames(answer, conversation.safety_status)
                        self.send_response(200)
                        self.send_header(
                            "Content-Type", "text/event-stream; charset=utf-8"
                        )
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("X-Content-Type-Options", "nosniff")
                        self.send_header(
                            "Set-Cookie",
                            f"solaceo_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=7200",
                        )
                        self.send_header("Content-Length", str(len(frame)))
                        self.end_headers()
                        self.wfile.write(frame)
                        self.wfile.flush()
                    else:
                        self._send(
                            200,
                            {
                                "reply": answer,
                                "safety_state": conversation.safety_status,
                                "category": decision.category,
                            },
                            token,
                        )
                    return
                self._send(
                    403,
                    {
                        "error": "AI voice inference is off. Review provider data handling and any usage charges, then explicitly set SOLACEO_ALLOW_VOICE_INFERENCE=1 in your local environment to enable it."
                    },
                    token,
                )
                return
            # Conversation.reply performs the authoritative conversation-level
            # pre-generation routing, active-state escalation, and output guard.
            answer = conversation.reply(message)
            if path == "/api/chat-stream":
                frame = _safe_sse_frames(answer, conversation.safety_status)
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header(
                    "Set-Cookie",
                    f"solaceo_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=7200",
                )
                self.send_header("Content-Length", str(len(frame)))
                self.end_headers()
                self.wfile.write(frame)
                self.wfile.flush()
            else:
                self._send(
                    200,
                    {"reply": answer, "safety_state": conversation.safety_status},
                    token,
                )
        except RuntimeError:
            self._send(
                503,
                {"error": "Local session capacity reached. Restart the local preview."},
            )
        except Exception:
            # Return only an exception class, never provider bodies, secrets, or request content.
            detail = (
                "The AI service is unavailable. Check local provider configuration."
            )
            self._send(503, {"error": detail}, token)


def main():
    bind_host = os.getenv("SOLACEO_MOBILE_BIND", "127.0.0.1").strip()
    print(f"Solaceo local preview: http://{bind_host}:{PORT}")
    print(
        "Private LAN device route enabled only with preview token. Synthetic test content only. Press Ctrl+C to stop."
    )
    ThreadingHTTPServer((bind_host, PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
