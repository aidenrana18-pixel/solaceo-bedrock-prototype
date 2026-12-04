"""Privacy-minimizing, transactional per-AWS-principal request quotas."""

import hashlib
import os
import time
from datetime import UTC, datetime
from typing import Any

import boto3
from botocore.exceptions import ClientError

REGION = os.getenv("AWS_REGION", "ap-southeast-2")
TABLE_NAME = os.getenv("RATE_LIMIT_TABLE", "")
MINUTE_LIMIT = int(os.getenv("RATE_LIMIT_PER_MINUTE", "10"))
DAILY_LIMIT = int(os.getenv("RATE_LIMIT_PER_DAY", "100"))


def principal_key(principal: str) -> str:
    if not isinstance(principal, str) or not principal.strip():
        raise ValueError("Authenticated principal is required")
    return hashlib.sha256(principal.strip().encode("utf-8")).hexdigest()


def consume_quota(
    principal: str, now: int | None = None, table: Any | None = None
) -> bool:
    """Consume minute and daily counters in one DynamoDB transaction.

    Either both counters increment or neither does. Conditional quota exhaustion
    returns False. All other storage/transaction failures raise and must fail closed.
    """
    if not TABLE_NAME and table is None:
        raise RuntimeError("Rate-limit table is not configured")
    timestamp = int(time.time() if now is None else now)
    digest = principal_key(principal)
    minute_bucket = timestamp // 60
    day_bucket = datetime.fromtimestamp(timestamp, UTC).strftime("%Y%m%d")
    resource = table or boto3.resource("dynamodb", region_name=REGION).Table(TABLE_NAME)
    client = resource.meta.client
    table_name = resource.name
    buckets = (
        (f"{digest}#m#{minute_bucket}", MINUTE_LIMIT, timestamp + 180),
        (f"{digest}#d#{day_bucket}", DAILY_LIMIT, timestamp + 172800),
    )
    updates = []
    for bucket, limit, ttl in buckets:
        updates.append(
            {
                "Update": {
                    "TableName": table_name,
                    "Key": {"quota_key": bucket},
                    "UpdateExpression": "SET expires_at = :ttl ADD request_count :one",
                    "ConditionExpression": "attribute_not_exists(request_count) OR request_count < :limit",
                    "ExpressionAttributeValues": {
                        ":ttl": ttl,
                        ":one": 1,
                        ":limit": limit,
                    },
                }
            }
        )
    try:
        client.transact_write_items(TransactItems=updates)
    except ClientError as exc:
        error = exc.response.get("Error", {}).get("Code")
        if error == "TransactionCanceledException":
            reasons = exc.response.get("CancellationReasons") or []
            if any(
                reason.get("Code") == "ConditionalCheckFailed" for reason in reasons
            ):
                return False
        raise
    return True


def _session_item_key(principal: str, session_id: str) -> str:
    if not isinstance(session_id, str) or not session_id or len(session_id) > 128:
        raise ValueError("A valid session identifier is required")
    return (
        f"session#{principal_key(principal)}#"
        f"{hashlib.sha256(session_id.encode('utf-8')).hexdigest()}"
    )


def _reservation_token_digest(expected_version: int, reservation_token: str) -> str:
    """Validate a lease owner token and return only its storage-safe digest."""
    if (
        isinstance(expected_version, bool)
        or not isinstance(expected_version, int)
        or expected_version < 0
    ):
        raise ValueError("A valid session version is required")
    if not isinstance(reservation_token, str) or len(reservation_token) < 24:
        raise ValueError("A valid reservation token is required")
    return hashlib.sha256(reservation_token.encode("utf-8")).hexdigest()


def reserve_session_turn(
    principal: str,
    session_id: str,
    expected_version: int,
    reservation_token: str,
    now: int | None = None,
    lease_seconds: int = 25,
    table: Any | None = None,
) -> bool:
    """Acquire a short, owner-bound turn lease before model inference.

    Only a token hash is stored. A competing request for the same signed version
    is rejected before paid inference. Expired leases can be reclaimed after a
    crashed invocation; no transcript or model output is persisted.
    """
    token_digest = _reservation_token_digest(expected_version, reservation_token)
    if (
        isinstance(lease_seconds, bool)
        or not isinstance(lease_seconds, int)
        or not 1 <= lease_seconds <= 30
    ):
        raise ValueError("Session lease must be between 1 and 30 seconds")
    if not TABLE_NAME and table is None:
        raise RuntimeError("Rate-limit table is not configured")
    timestamp = int(time.time() if now is None else now)
    key = _session_item_key(principal, session_id)
    resource = table or boto3.resource("dynamodb", region_name=REGION).Table(TABLE_NAME)
    values = {
        ":zero": 0,
        ":now": timestamp,
        ":lease": timestamp + lease_seconds,
        ":ttl": timestamp + 7200,
        ":token": token_digest,
    }
    if expected_version == 0:
        version_condition = "attribute_not_exists(session_version) OR (session_version = :zero AND expires_at > :now)"
    else:
        values[":expected"] = expected_version
        version_condition = "session_version = :expected AND expires_at > :now"
    condition = f"({version_condition}) AND (attribute_not_exists(pending_token) OR pending_until <= :now)"
    try:
        resource.meta.client.update_item(
            TableName=resource.name,
            Key={"quota_key": key},
            UpdateExpression=(
                "SET session_version = if_not_exists(session_version, :zero), "
                "pending_token = :token, pending_until = :lease, expires_at = :ttl"
            ),
            ConditionExpression=condition,
            ExpressionAttributeValues=values,
        )
    except ClientError as exc:
        if (
            exc.response.get("Error", {}).get("Code")
            == "ConditionalCheckFailedException"
        ):
            return False
        raise
    return True


def commit_session_turn(
    principal: str,
    session_id: str,
    expected_version: int,
    reservation_token: str,
    now: int | None = None,
    table: Any | None = None,
) -> bool:
    """Commit a reserved turn only while its lease and ownership token are valid."""
    token_digest = _reservation_token_digest(expected_version, reservation_token)
    timestamp = int(time.time() if now is None else now)
    if not TABLE_NAME and table is None:
        raise RuntimeError("Rate-limit table is not configured")
    resource = table or boto3.resource("dynamodb", region_name=REGION).Table(TABLE_NAME)
    try:
        resource.meta.client.update_item(
            TableName=resource.name,
            Key={"quota_key": _session_item_key(principal, session_id)},
            UpdateExpression="SET session_version = :next, expires_at = :ttl REMOVE pending_token, pending_until",
            ConditionExpression="session_version = :expected AND pending_token = :token AND pending_until > :now",
            ExpressionAttributeValues={
                ":expected": expected_version,
                ":next": expected_version + 1,
                ":token": token_digest,
                ":now": timestamp,
                ":ttl": timestamp + 7200,
            },
        )
    except ClientError as exc:
        if (
            exc.response.get("Error", {}).get("Code")
            == "ConditionalCheckFailedException"
        ):
            return False
        raise
    return True


def release_session_turn(
    principal: str,
    session_id: str,
    expected_version: int,
    reservation_token: str,
    table: Any | None = None,
) -> bool:
    """Release a failed invocation's lease without advancing the session."""
    token_digest = _reservation_token_digest(expected_version, reservation_token)
    if not TABLE_NAME and table is None:
        raise RuntimeError("Rate-limit table is not configured")
    resource = table or boto3.resource("dynamodb", region_name=REGION).Table(TABLE_NAME)
    try:
        resource.meta.client.update_item(
            TableName=resource.name,
            Key={"quota_key": _session_item_key(principal, session_id)},
            UpdateExpression="REMOVE pending_token, pending_until",
            ConditionExpression="session_version = :expected AND pending_token = :token",
            ExpressionAttributeValues={
                ":expected": expected_version,
                ":token": token_digest,
            },
        )
    except ClientError as exc:
        if (
            exc.response.get("Error", {}).get("Code")
            == "ConditionalCheckFailedException"
        ):
            return False
        raise
    return True
