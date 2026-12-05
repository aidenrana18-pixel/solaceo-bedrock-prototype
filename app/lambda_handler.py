"""AWS Lambda entry point. Request content is never logged."""

import json
import logging
import os
import time
from typing import Any

from .auth import AuthenticationError, consumer_key_from_event
from .core import generate_safe_reply, safety_handoff
from .history_signing import (
    HistoryIntegrityError,
    sign_history,
    verify_history_signature,
)
from .observability import METRICS
from .owner_conversation_log import build_record, write_record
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
from .safety_policy import POLICY_VERSION
from .system_prompt import SYSTEM_VERSION
from .turn_execution import execute_turn


def handler(event: Any, context: Any) -> dict[str, Any]:
    try:
        return _handle_request(event, context)
    finally:
        METRICS.emit_cloudwatch_emf()


def _normalize_cognito_groups(raw_groups: Any) -> list[str]:
    """Normalize API Gateway Cognito group claims without granting on malformed input."""
    normalized: list[str] = []
    pending: list[Any] = (
        raw_groups if isinstance(raw_groups, list) else [raw_groups]
    )
    for _ in range(4):
        next_pending: list[Any] = []
        for value in pending:
            if isinstance(value, list):
                next_pending.extend(value)
            elif isinstance(value, str):
                candidate = value.strip()
                if not candidate:
                    continue
                try:
                    decoded = json.loads(candidate)
                except json.JSONDecodeError:
                    decoded = None
                if isinstance(decoded, (list, str)):
                    next_pending.append(decoded)
                else:
                    normalized.extend(
                        part.strip().strip("\\"'")
                        for part in candidate.split(",")
                        if part.strip().strip("\\"'")
                    )
        pending = next_pending
        if not pending:
            break
    # A remaining value means the claim exceeded the supported nesting depth.
    return [] if pending else normalized


def _handle_request(event: Any, context: Any) -> dict[str, Any]:
    started_at = time.perf_counter()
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
        normalized_groups = _normalize_cognito_groups(
            claims.get("cognito:groups", [])
        )
        required_group = os.environ.get(
            "SOLACEO_REQUIRED_COGNITO_GROUP", "solaceo-ai-operator"
        )
        if required_group not in normalized_groups:
            # Diagnostic metadata only. Never log token values, user identifiers,
            # email addresses, or message content.
            logging.getLogger(__name__).warning(
                "Owner group authorization rejected: %s",
                json.dumps(
                    {
                        "event": "owner_group_authorization_rejected",
                        "groups_claim_present": "cognito:groups" in claims,
                        "groups_claim_type": type(
                            claims.get("cognito:groups")
                        ).__name__,
                        "normalized_group_count": len(normalized_groups),
                        "required_group_match": False,
                    },
                    separators=(",", ":"),
                    sort_keys=True,
                ),
            )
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
    # This endpoint is already restricted to the dedicated owner Cognito group.
    # Transcript logging is opt-in at deployment and failures never break chat.
    if os.getenv("SOLACEO_OWNER_TRANSCRIPT_LOGGING_ENABLED", "false").lower() in {
        "1",
        "true",
        "yes",
    }:
        try:
            log_record = build_record(
                principal=principal,
                session_id=session_id,
                message=request.message,
                reply=response_payload.get("reply")
                if isinstance(response_payload, dict)
                else None,
                history=history,
                status_code=status,
                safety_category=response_payload.get("safety_category")
                if isinstance(response_payload, dict)
                else None,
                started_at=started_at,
                model_id=os.getenv("BEDROCK_MODEL_ID", "amazon.nova-lite-v1:0"),
                provider=os.getenv("SOLACEO_PROVIDER", "bedrock"),
                request_id=getattr(context, "aws_request_id", None),
                safety_policy_version=POLICY_VERSION,
                prompt_version=SYSTEM_VERSION,
                output_guard_blocked=(
                    response_payload.get("reply")
                    == "I can offer general emotional support, but I can’t diagnose, prescribe, or replace professional care. Would it help to identify one safe next step?"
                )
                if isinstance(response_payload, dict)
                else False,
                retention_days=int(
                    os.getenv("OWNER_CONVERSATION_LOG_RETENTION_DAYS", "30")
                ),
            )
            write_record(log_record)
        except Exception:
            logging.getLogger(__name__).exception("Owner transcript audit write failed")
            METRICS.record_transcript_log_error()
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
