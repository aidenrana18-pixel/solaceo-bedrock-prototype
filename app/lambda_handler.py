"""AWS Lambda entry point. Request content is never logged."""

import json
import os
from typing import Any

from .auth import AuthenticationError, consumer_key_from_event
from .core import generate_safe_reply, safety_handoff
from .history_signing import (
    HistoryIntegrityError,
    sign_history,
    verify_history_signature,
)
from .observability import METRICS
from .rate_limit import (
    commit_session_turn,
    consume_quota,
    release_session_turn,
    reserve_session_turn,
)
from .request_validation import (
    RequestValidationError,
    decode_request_body,
    validate_chat_request,
)
from .turn_execution import execute_turn


def handler(event: Any, context: Any) -> dict[str, Any]:
    try:
        return _handle_request(event, context)
    finally:
        METRICS.emit_cloudwatch_emf()


def _handle_request(event: Any, context: Any) -> dict[str, Any]:
    event = event if isinstance(event, dict) else {}
    try:
        payload = decode_request_body(event)
        request = validate_chat_request(payload)
    except RequestValidationError as exc:
        return _response(exc.status_code, {"error": exc.public_message})

    # Authentication alone is insufficient: only members of the dedicated
    # Cognito owner group may use this research endpoint. API Gateway supplies
    # these claims after validating the JWT signature and issuer.
    try:
        claims = event["requestContext"]["authorizer"]["jwt"]["claims"]
        raw_groups = claims.get("cognito:groups", [])
        if isinstance(raw_groups, str):
            try:
                raw_groups = json.loads(raw_groups)
            except (TypeError, json.JSONDecodeError):
                raw_groups = [raw_groups]
        if not isinstance(raw_groups, list):
            raw_groups = []
        required_group = os.environ.get(
            "SOLACEO_REQUIRED_COGNITO_GROUP", "solaceo-ai-operator"
        )
        if required_group not in raw_groups:
            return _response(
                403, {"error": "This account is not authorized to use Solaceo AI."}
            )
    except (TypeError, KeyError, AttributeError):
        return _response(401, {"error": "Authenticated identity is required."})

    history = request.history
    session_id = request.session_id
    signature = request.signature
    history_version = request.history_version
    safety_category = request.safety_category
    bootstrap_session = request.bootstrap_session
    # Trust only claims supplied by the API Gateway JWT authorizer.
    try:
        principal = consumer_key_from_event(event)
    except AuthenticationError:
        return _response(401, {"error": "Authenticated identity is required."})
    try:
        if bootstrap_session:
            sign_history(
                principal, session_id, [], history_version=0, safety_category=None
            )
        elif not verify_history_signature(
            signature,
            principal,
            session_id,
            history,
            history_version=history_version,
            safety_category=safety_category,
        ):
            return _response(
                503, {"error": "Conversation integrity protection is unavailable."}
            )
    except HistoryIntegrityError:
        return _response(
            503, {"error": "Conversation integrity protection is unavailable."}
        )
    status, response_payload = execute_turn(
        principal,
        request,
        assess_safety=safety_handoff,
        reserve=reserve_session_turn,
        consume=consume_quota,
        release=release_session_turn,
        generate=generate_safe_reply,
        sign=sign_history,
        commit=commit_session_turn,
    )
    return _response(status, response_payload)


def _response(status: int, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": {
            "content-type": "application/json; charset=utf-8",
            "cache-control": "no-store",
            "x-content-type-options": "nosniff",
            "x-frame-options": "DENY",
            "referrer-policy": "no-referrer",
            "strict-transport-security": "max-age=31536000; includeSubDomains",
        },
        "body": json.dumps(payload, ensure_ascii=False),
    }
