"""AWS Lambda entry point. Request content is never logged."""
import json
import secrets

from .auth import AuthenticationError, consumer_key_from_event
from .core import generate_safe_reply, safety_handoff
from .history_signing import HistoryIntegrityError, sign_history, verify_history_signature
from .observability import METRICS
from .request_validation import RequestValidationError, decode_request_body, validate_chat_request
from .rate_limit import (
    commit_session_turn,
    consume_quota,
    release_session_turn,
    reserve_session_turn,
)


def handler(event, context):
    try:
        return _handle_request(event, context)
    finally:
        METRICS.emit_cloudwatch_emf()


def _handle_request(event, context):
    event = event if isinstance(event, dict) else {}
    try:
        payload = decode_request_body(event)
        request = validate_chat_request(payload)
    except RequestValidationError as exc:
        return _response(exc.status_code, {"error": exc.public_message})

    message = request.message
    history = request.history
    session_id = request.session_id
    signature = request.signature
    history_version = request.history_version
    safety_category = request.safety_category
    locale = request.locale
    bootstrap_session = request.bootstrap_session
    has_history_context = True
    # Trust only claims supplied by the API Gateway JWT authorizer.
    try:
        principal = consumer_key_from_event(event)
    except AuthenticationError:
        return _response(401, {"error": "Authenticated identity is required."})
    if has_history_context:
        try:
            if bootstrap_session:
                sign_history(principal, session_id, [], history_version=0, safety_category=None)
            elif not verify_history_signature(
                signature, principal, session_id, history,
                history_version=history_version, safety_category=safety_category,
            ):
                return _response(503, {"error": "Conversation integrity protection is unavailable."})
        except HistoryIntegrityError:
            return _response(503, {"error": "Conversation integrity protection is unavailable."})
    # Assess deterministic safety before the ordinary paid-inference quota.
    # This path never invokes a model provider. JWT authentication, API Gateway
    # throttling, account-shared Lambda concurrency capacity and signed-session integrity remain.
    try:
        handoff, handoff_category = safety_handoff(
            message,
            history=history,
            locale=locale,
            safety_category=safety_category,
        )
    except Exception:
        return _response(503, {"error": "Safety assessment is temporarily unavailable."})

    reservation_token = None
    reservation_active = False
    try:
        if has_history_context:
            reservation_token = secrets.token_urlsafe(32)
            reserved = reserve_session_turn(
                principal, session_id, history_version, reservation_token
            )
            if not reserved:
                return _response(409, {"error": "This conversation already has a request in progress or is out of date. Start a new conversation before continuing."})
            reservation_active = True

        # Only ordinary model-backed turns consume the standard inference quota.
        # Deterministic safety handoffs are low-cost, authenticated, non-model
        # responses and must not be suppressed by exhaustion of paid inference quota.
        if handoff is None:
            try:
                allowed = consume_quota(principal)
            except Exception:
                if reservation_active and reservation_token:
                    release_session_turn(principal, session_id, history_version, reservation_token)
                    reservation_active = False
                return _response(503, {"error": "Request protection is temporarily unavailable."})
            if not allowed:
                if reservation_active and reservation_token:
                    release_session_turn(principal, session_id, history_version, reservation_token)
                    reservation_active = False
                return _response(429, {"error": "Request limit reached. Please try again later."})

        if handoff is not None:
            answer, next_safety_category = handoff, handoff_category
        else:
            answer = generate_safe_reply(message, history=history)
            next_safety_category = None

        response_payload = {"reply": answer}
        if has_history_context:
            updated_history = history + [{"role": "user", "content": message}, {"role": "assistant", "content": answer}]
            # Keep complete turns while respecting message-count and total-character bounds.
            while len(updated_history) > 16 or sum(len(item["content"]) for item in updated_history) > 8_000:
                updated_history = updated_history[2:]
            next_version = history_version + 1
            response_payload.update({
                "session_id": session_id,
                "history": updated_history,
                "history_version": next_version,
                "safety_category": next_safety_category,
                "history_signature": sign_history(
                    principal, session_id, updated_history,
                    history_version=next_version,
                    safety_category=next_safety_category,
                ),
            })
            committed = commit_session_turn(
                principal, session_id, history_version, reservation_token
            )
            if not committed:
                reservation_active = False
                return _response(409, {"error": "This conversation lease expired or became stale. Start a new session to continue."})
            reservation_active = False
        return _response(200, response_payload)
    except Exception:
        if reservation_active and reservation_token:
            try:
                release_session_turn(principal, session_id, history_version, reservation_token)
            except Exception:
                # The short lease expires automatically if the store is unavailable.
                pass
        return _response(503, {"error": "The prototype is temporarily unavailable."})

def _response(status, payload):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-content-type-options": "nosniff", "x-frame-options": "DENY", "referrer-policy": "no-referrer", "strict-transport-security": "max-age=31536000; includeSubDomains"},
        "body": json.dumps(payload, ensure_ascii=False),
    }
