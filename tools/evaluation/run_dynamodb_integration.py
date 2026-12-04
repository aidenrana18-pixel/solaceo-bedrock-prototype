"""Create a disposable one-key DynamoDB table, run concurrency tests, then delete it.

Local mode accepts loopback DynamoDB Local only. AWS mode requires an explicit
account ID and --confirm-aws-resources; the temporary table is always deleted.
"""

from __future__ import annotations

import argparse
import os
import sys
import unittest
import uuid
from pathlib import Path
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
os.chdir(REPO_ROOT)

import boto3
from botocore.exceptions import BotoCoreError, ClientError, WaiterError


def validate_local_endpoint(endpoint: str) -> None:
    parsed = urlparse(endpoint)
    if parsed.scheme != "http" or parsed.hostname not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        raise ValueError("Local mode only permits an HTTP loopback DynamoDB endpoint")
    if not parsed.port:
        raise ValueError("Specify the DynamoDB Local port explicitly")


def create_table(resource, table_name: str, local: bool):
    kwargs = {
        "TableName": table_name,
        "AttributeDefinitions": [{"AttributeName": "quota_key", "AttributeType": "S"}],
        "KeySchema": [{"AttributeName": "quota_key", "KeyType": "HASH"}],
        "BillingMode": "PAY_PER_REQUEST",
    }
    if not local:
        kwargs["Tags"] = [
            {"Key": "Project", "Value": "Solaceo"},
            {"Key": "Purpose", "Value": "DisposableDynamoDBIntegrationTest"},
            {"Key": "ManagedBy", "Value": "run_dynamodb_integration.py"},
        ]
    table = resource.create_table(**kwargs)
    try:
        table.wait_until_exists()
    except (BotoCoreError, WaiterError):
        try:
            table.delete()
        finally:
            raise
    return table


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("local", "aws"), required=True)
    parser.add_argument(
        "--endpoint", help="DynamoDB Local endpoint, e.g. http://127.0.0.1:8000"
    )
    parser.add_argument("--region", default="ap-southeast-2")
    parser.add_argument("--profile", help="Optional AWS CLI profile for AWS mode")
    parser.add_argument(
        "--expected-account", help="Required AWS account ID for AWS mode"
    )
    parser.add_argument(
        "--confirm-aws-resources",
        action="store_true",
        help="Explicitly permit temporary AWS table creation/deletion",
    )
    args = parser.parse_args()

    local = args.mode == "local"
    if local:
        endpoint = args.endpoint or "http://127.0.0.1:8000"
        validate_local_endpoint(endpoint)
        session = boto3.Session(region_name=args.region)
        resource = session.resource(
            "dynamodb",
            endpoint_url=endpoint,
            aws_access_key_id="local",
            aws_secret_access_key="local",  # nosec B106
        )
        print(
            f"Using loopback DynamoDB Local at {endpoint}; no AWS resources will be created."
        )
    else:
        if not args.confirm_aws_resources or not args.expected_account:
            parser.error(
                "AWS mode requires --expected-account and --confirm-aws-resources"
            )
        if not args.expected_account.isdigit() or len(args.expected_account) != 12:
            parser.error("--expected-account must be a 12-digit AWS account ID")
        if args.profile:
            os.environ["AWS_PROFILE"] = args.profile
        session = boto3.Session(profile_name=args.profile, region_name=args.region)
        identity = session.client("sts").get_caller_identity()
        if identity.get("Account") != args.expected_account:
            raise RuntimeError(
                "Authenticated AWS account does not match --expected-account; refusing to create resources"
            )
        print(
            f"Verified AWS account {identity['Account']} in {args.region}. Creating one disposable on-demand table."
        )
        resource = session.resource("dynamodb")

    table_name = f"solaceo-it-{uuid.uuid4().hex[:16]}"
    table = None
    os.environ["AWS_REGION"] = args.region
    os.environ["SOLACEO_DDB_INTEGRATION_TABLE"] = table_name
    if local:
        os.environ["SOLACEO_DDB_INTEGRATION_ENDPOINT"] = endpoint
    else:
        os.environ.pop("SOLACEO_DDB_INTEGRATION_ENDPOINT", None)

    exit_code = 1
    try:
        table = create_table(resource, table_name, local)
        print(
            f"Created disposable table {table_name}; running DynamoDB integration suite."
        )
        loader = unittest.TestLoader()
        suite = loader.discover(
            "tests", pattern="test_rate_limit_dynamodb_integration.py"
        )
        if loader.errors or suite.countTestCases() == 0:
            raise RuntimeError(
                "Integration test discovery failed or found no tests: "
                + " | ".join(loader.errors)
            )
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        exit_code = 0 if result.wasSuccessful() else 1
    finally:
        if table is not None:
            try:
                table.delete()
                resource.meta.client.get_waiter("table_not_exists").wait(
                    TableName=table_name
                )
                print(f"Deleted disposable table {table_name}.")
            except (BotoCoreError, WaiterError, ClientError) as exc:
                exit_code = 1
                print(
                    f"WARNING: Could not delete disposable table {table_name}: {exc}",
                    file=sys.stderr,
                )
                print(
                    "Delete it manually in the AWS console immediately.",
                    file=sys.stderr,
                )
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
