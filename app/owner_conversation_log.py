"""Owner-only, TTL-bounded transcript audit storage for research evaluation."""

from __future__ import annotations

import hashlib
import os
import time
from datetime import datetime, timezone
from typing import Any


def _owner_key(principal: str) -> str:
    if not isinstance(principal, str) or not principal:
        raise ValueError("An authenticated owner principal is required")
    return hashlib.sha256(principal.encode("utf-8")).hexdigest()


def build_record(
    *,
    principal: str,
    session_id: str,
    message: str,
    reply: str | None,
    history: list[dict[str, str]],
    status_code: int,
    safety_category: str | None,
    started_at: float,
    model_id: str,
    provider: str,
    request_id: str | None = None,
    safety_policy_version: str = "unknown",
    prompt_version: str = "unknown",
    output_guard_blocked: bool = False,
    retention_days: int = 30,
) -> dict[str, Any]:
    """Build a bounded record; never accept arbitrary headers or raw JWTs."""
    if not isinstance(session_id, str) or not session_id:
        raise ValueError("A session identifier is required")
    if not isinstance(message, str) or not message:
        raise ValueError("A user message is required")
    if retention_days < 1 or retention_days > 365:
        raise ValueError("Retention must be between 1 and 365 days")
    now = datetime.now(timezone.utc)
    timestamp = now.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    safe_request_id = request_id if isinstance(request_id, str) else "unknown"
    safe_request_id = (
        "".join(c for c in safe_request_id if c.isalnum() or c in "-_")[:80]
        or "unknown"
    )
    session_hash = hashlib.sha256(session_id.encode("utf-8")).hexdigest()[:24]
    history_snapshot = [
        {"role": item["role"], "content": item["content"]}
        for item in history
        if isinstance(item, dict)
        and item.get("role") in {"user", "assistant"}
        and isinstance(item.get("content"), str)
    ][-16:]
    return {
        "owner_id": _owner_key(principal),
        "turn_key": f"{timestamp}#{session_hash}#{safe_request_id}",
        "session_hash": session_hash,
        "created_at": timestamp,
        "expires_at": int(now.timestamp()) + retention_days * 86400,
        "user_message": message[:4000],
        "assistant_reply": reply[:4000] if isinstance(reply, str) else None,
        "prior_history": history_snapshot,
        "http_status": int(status_code),
        "safety_handoff": safety_category is not None,
        "safety_category": safety_category or "none",
        "safety_policy_version": str(safety_policy_version)[:64],
        "prompt_version": str(prompt_version)[:64],
        "output_guard_blocked": bool(output_guard_blocked),
        "model_id": str(model_id)[:128],
        "provider": str(provider)[:32],
        "latency_ms": max(0, int((time.perf_counter() - started_at) * 1000)),
        "request_id": safe_request_id,
    }


def write_record(
    record: dict[str, Any], *, table_name: str | None = None, table: Any = None
) -> None:
    """Persist one record. AWS credentials and table access come from the Lambda role."""
    name = table_name or os.getenv("OWNER_CONVERSATION_LOG_TABLE", "")
    if table is None:
        if not name:
            raise RuntimeError("Owner conversation log table is not configured")
        import boto3

        table = boto3.resource(
            "dynamodb", region_name=os.getenv("AWS_REGION", "ap-southeast-2")
        ).Table(name)
    table.put_item(Item=record, ConditionExpression="attribute_not_exists(turn_key)")
