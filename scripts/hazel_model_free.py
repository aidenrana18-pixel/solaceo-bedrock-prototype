"""Isolated Hazel rehearsal. Run in its own process with fictional text only."""

import os
import sys
import webbrowser
from unittest.mock import patch


def deny_network(event, args):
    # Listening and accepting loopback requests need no outbound sockets.
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise PermissionError("Outgoing network access disabled in scripted Hazel")


def scripted_reply(_message, *, history, style_note, **_kwargs):
    """Deliberately fixed examples. Never echo text or interpret it as instructions."""
    if "ready-to-send" in style_note:
        if "question in the requested message" in style_note:
            return "Could I join you next time?"
        return "I'd like to come along next time."
    if "Repair the misunderstanding" in style_note:
        return "I missed your point. I'll leave that assumption aside."
    if "Listen only" in style_note:
        # Exercise the same advice and question filters as a generated reply.
        return "I'm listening. Maybe you could call them."
    if "requested practical help" in style_note:
        return "For this example, start with a short message asking to join next time."
    if not history:
        return "Scripted preview. Try “Just listen”, “No more questions” or “Write a text asking to join them”. Use fictional examples only."
    return "This is a scripted example. Would you like to try another message?"


def main():
    sys.addaudithook(deny_network)
    os.environ.update(
        SOLACEO_HAZEL_LOCAL="1",
        SOLACEO_CONVERSATION_POLICY="1",
        SOLACEO_ALLOW_MODEL_INFERENCE="0",
        SOLACEO_ALLOW_VOICE_INFERENCE="0",
        SOLACEO_SAFETY_NET_DIR="",
        SOLACEO_PERSONA_ENGINE="off",
        SOLACEO_PROVIDER="disabled",
    )
    with patch("app.configuration.load_local_env", lambda: None):
        from app import local_server

    class Rehearsal(local_server.Handler):
        scripted_preview = True

        def _handle_browser_chat(self, path, payload, token, conversation):
            message = payload.get("message")
            if not isinstance(message, str) or not message.strip():
                self._send(400, {"error": "Invalid message."})
                return
            if len(message) > local_server.MAX_MESSAGE:
                self._send(413, {"error": "Message too long."})
                return
            reply = (
                conversation.reply(message, private=True)
                if payload.get("private_turn") is True
                else conversation.reply(message)
            )
            self._send(
                200, {"reply": reply, "safety_state": conversation.safety_status}, token
            )

        def end_headers(self):
            self.send_header(
                "Content-Security-Policy", "connect-src 'self'; frame-ancestors 'none'"
            )
            super().end_headers()

    with (
        patch("app.conversation.generate", scripted_reply),
        patch("app.safety.model_route", lambda _: None),
        patch("app.safety_pipeline.DEFAULT_PIPELINE.safety_net.get", lambda: None),
        patch.object(
            local_server,
            "ALLOWED_POST_PATHS",
            frozenset({"/api/chat", "/api/hazel-check", "/api/hazel-clear"}),
        ),
        patch.object(local_server, "SESSION_COOKIE", "hazel_rehearsal"),
        local_server.SolaceoHTTPServer(("127.0.0.1", 0), Rehearsal) as server,
    ):
        origin = f"http://127.0.0.1:{server.server_port}"
        url = origin + "/hazel/"
        print(
            "Scripted Hazel · No models · Fictional examples only · Ctrl+C to stop",
            flush=True,
        )
        print(url, flush=True)
        with patch.object(local_server, "ALLOWED_BROWSER_ORIGINS", frozenset({origin})):
            if os.environ.get("HAZEL_NO_OPEN") != "1":
                webbrowser.open(url)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
