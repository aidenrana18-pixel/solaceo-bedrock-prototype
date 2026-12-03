"""Privacy-minimizing, transactional per-AWS-principal request quotas."""
import hashlib
import os
import time
from datetime import datetime, timezone

import boto3
from boto3.dynamodb.types import TypeSerializer
from botocore.exceptions import ClientError

REGION = os.getenv("AWS_REGION", "ap-southeast-2")
TABLE_NAME = os.getenv("RATE_LIMIT_TABLE", "")
MINUTE_LIMIT = int(os.getenv("RATE_LIMIT_PER_MINUTE", "10"))
DAILY_LIMIT = int(os.getenv("RATE_LIMIT_PER_DAY", "100"))
_SERIALIZER = TypeSerializer()


def principal_key(principal: str) -> str:
    if not isinstance(principal, str) or not principal.strip():
        raise ValueError("Authenticated principal is required")
    return hashlib.sha256(principal.strip().encode("utf-8")).hexdigest()


def _av_map(values):
    return {key: _SERIALIZER.serialize(value) for key, value in values.items()}


def consume_quota(principal: str, now: int | None = None, table=None) -> bool:
    """Consume minute and daily counters in one DynamoDB transaction.

    Either both counters increment or neither does. Conditional quota exhaustion
    returns False. All other storage/transaction failures raise and must fail closed.
    """
    if not TABLE_NAME and table is None:
        raise RuntimeError("Rate-limit table is not configured")
    timestamp = int(time.time() if now is None else now)
    digest = principal_key(principal)
    minute_bucket = timestamp // 60
    day_bucket = datetime.fromtimestamp(timestamp, timezone.utc).strftime("%Y%m%d")
    resource = table or boto3.resource("dynamodb", region_name=REGION).Table(TABLE_NAME)
    client = resource.meta.client
    table_name = resource.name
    buckets = (
        (f"{digest}#m#{minute_bucket}", MINUTE_LIMIT, timestamp + 180),
        (f"{digest}#d#{day_bucket}", DAILY_LIMIT, timestamp + 172800),
    )
    updates = []
    for bucket, limit, ttl in buckets:
        updates.append({
            "Update": {
                "TableName": table_name,
                "Key": {"quota_key": {"S": bucket}},
                "UpdateExpression": "SET expires_at = :ttl ADD request_count :one",
                "ConditionExpression": "attribute_not_exists(request_count) OR request_count < :limit",
                "ExpressionAttributeValues": _av_map({":ttl": ttl, ":one": 1, ":limit": limit}),
            }
        })
    try:
        client.transact_write_items(TransactItems=updates)
    except ClientError as exc:
        error = exc.response.get("Error", {}).get("Code")
        if error == "TransactionCanceledException":
            reasons = exc.response.get("CancellationReasons") or []
            if any(reason.get("Code") == "ConditionalCheckFailed" for reason in reasons):
                return False
        raise
    return True



def consume_session_version(
    principal: str,
    session_id: str,
    expected_version: int,
    now: int | None = None,
    table=None,
) -> bool:
    """Atomically advance an owner-bound session sequence to prevent signed-history replay."""
    if not isinstance(session_id, str) or not session_id or len(session_id) > 128:
        raise ValueError("A valid session identifier is required")
    if isinstance(expected_version, bool) or not isinstance(expected_version, int) or expected_version < 0:
        raise ValueError("A valid session version is required")
    if not TABLE_NAME and table is None:
        raise RuntimeError("Rate-limit table is not configured")
    timestamp = int(time.time() if now is None else now)
    owner_digest = principal_key(principal)
    session_digest = hashlib.sha256(session_id.encode("utf-8")).hexdigest()
    key = f"session#{owner_digest}#{session_digest}"
    resource = table or boto3.resource("dynamodb", region_name=REGION).Table(TABLE_NAME)
    values = {":ttl": timestamp + 7200, ":one": 1}
    if expected_version == 0:
        condition = "attribute_not_exists(session_version)"
    else:
        condition = "session_version = :expected AND expires_at > :now"
        values[":expected"] = expected_version
        values[":now"] = timestamp
    try:
        resource.meta.client.update_item(
            TableName=resource.name,
            Key={"quota_key": {"S": key}},
            UpdateExpression="SET expires_at = if_not_exists(expires_at, :ttl) ADD session_version :one",
            ConditionExpression=condition,
            ExpressionAttributeValues=_av_map(values),
        )
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code")
        if code == "ConditionalCheckFailedException":
            return False
        raise
    return True
