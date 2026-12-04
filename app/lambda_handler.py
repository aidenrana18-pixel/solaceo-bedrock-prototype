"""AWS Lambda entry point. Request content is never logged."""
import base64
import json
import secrets

from .auth import AuthenticationError, consumer_key_from_event
from .core import generate_safe_reply, safety_handoff
from .history_signing import (
    HistoryIntegrityError,
    sign_history,
    validate_history,
    verify_history_signature,
)
from .input_validation import normalize_message
from .observability import METRICS
from .rate_limit import (
    commit_session_turn,
    consume_quota,
    release_session_turn,
    reserve_session_turn,
)

MAX_BODY_BYTES = 60_000
MAX_MESSAGE_CHARS = 4_000


def _unique_json_object(pairs):
    """Reject duplicate object keys instead of accepting parser ambiguity."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key")
        result[key] = value
    return result


def _reject_nonstandard_json_constant(_value):
    """Reject NaN and Infinity, which are not valid JSON values."""
    raise ValueError("Non-standard JSON numeric constant")


def handler(event, context):
    try:
        return _handle_request(event, context)
    finally:
        METRICS.emit_cloudwatch_emf()


def _handle_request(event, context):
    event = event if isinstance(event, dict) else {}
    body = event.get("body")
    if body is None:
        return _response(400, {"error": "A JSON request body is required."})
    if not isinstance(body, (str, bytes)):
        return _response(400, {"error": "The request body must be JSON text."})
    try:
        if event.get("isBase64Encoded") is True:
            raw = base64.b64decode(body, validate=True)
        else:
            raw = body.encode("utf-8") if isinstance(body, str) else body
        if len(raw) > MAX_BODY_BYTES:
            return _response(413, {"error": "The request body is too large."})
        payload = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique_json_object,
            parse_constant=_reject_nonstandard_json_constant,
        )
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return _response(400, {"error": "The request body must contain valid JSON."})
    if not isinstance(payload, dict):
        return _response(400, {"error": "The JSON body must be an object."})
    message = payload.get("message")
    if not isinstance(message, str) or not message.strip():
        return _response(400, {"error": "Provide a non-empty message."})
    try:
        message = normalize_message(message)
    except ValueError:
        return _response(400, {"error": "Provide a valid text message."})
    if len(message) > MAX_MESSAGE_CHARS:
        return _response(413, {"error": "The message is too long."})
    history = payload.get("history", [])
    session_id = payload.get("session_id")
    signature = payload.get("history_signature")
    history_version = payload.get("history_version", 0)
    safety_category = payload.get("safety_category")
    if safety_category is not None and (not isinstance(safety_category, str) or safety_category not in {
        "emergency", "self_harm", "child_safety", "abuse",
        "medication", "third_party_risk", "uncertain_risk",
    }):
        return _response(400, {"error": "Conversation safety state is invalid."})
    if isinstance(history_version, bool) or not isinstance(history_version, int) or history_version < 0:
        return _response(400, {"error": "Conversation version is invalid."})
    if session_id is not None and (
        not isinstance(session_id, str) or not session_id
        or len(session_id) > 128
        or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for char in session_id)
    ):
        return _response(400, {"error": "A valid session identifier is required."})
    if not isinstance(history, list):
        return _response(400, {"error": "Conversation history is invalid."})
    try:
        history = validate_history(history)
    except HistoryIntegrityError:
        return _response(400, {"error": "Conversation history is invalid."})
    if not session_id:
        return _response(400, {"error": "A session identifier is required for protected cloud conversations."})
    has_history_context = True
    bootstrap_session = bool(not history and not signature and history_version == 0 and safety_category is None)
    if has_history_context and (not session_id or (not signature and not bootstrap_session)):
        return _response(400, {"error": "Signed conversation history is required."})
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
            locale=payload.get("locale"),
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
