# DynamoDB reservation integration testing

## What is covered

`tests/test_rate_limit_dynamodb_integration.py` exercises the production `app.rate_limit` functions against a real DynamoDB-compatible service rather than mocks:

- 24 simultaneous reservations for the same principal/session/version, repeated across five independent sessions; exactly one request may win each race.
- A committed version cannot be replayed.
- An expired lease can be reclaimed, while the former owner cannot commit after replacement.
- Only the reservation owner can release a lease; release does not advance the version.
- Session identifiers are scoped to the authenticated principal.
- Stored reservation items contain hashed principal/session identifiers and a token digest, not raw identifiers, reservation tokens, messages or transcripts.

The integration suite creates only a disposable one-partition-key table. It does not invoke Lambda, API Gateway, Bedrock or any model provider.

## Option A: DynamoDB Local, no AWS resources

Start DynamoDB Local separately and bind it to loopback, for example `http://127.0.0.1:8000`. The runner refuses remote endpoints in local mode.

```bash
.venv/bin/python tools/evaluation/run_dynamodb_integration.py \
  --mode local \
  --endpoint http://127.0.0.1:8000
```

The runner creates a randomly named table, runs the integration suite, and deletes the table in a `finally` block. DynamoDB Local must already be running. It is not bundled in this repository.

## Option B: disposable AWS DynamoDB table

Use only a dedicated non-production AWS account or sandbox. The AWS CLI session must be authenticated and have permission to call STS, create/tag/describe/delete DynamoDB tables, update items and read items. The runner checks the authenticated 12-digit account ID against the value supplied on the command line before creating anything.

```bash
aws login
aws sts get-caller-identity

.venv/bin/python tools/evaluation/run_dynamodb_integration.py \
  --mode aws \
  --region ap-southeast-2 \
  --expected-account YOUR_12_DIGIT_SANDBOX_ACCOUNT_ID \
  --confirm-aws-resources
```

If using a named profile, add `--profile PROFILE_NAME`. The runner creates a uniquely named, on-demand DynamoDB table tagged for Solaceo integration testing, runs the tests, and deletes the table. The table is not the production `RateLimitTable` and no application stack is deployed. The AWS test incurs small, non-zero DynamoDB request charges. A budget alert is not a hard spending cap.

If automatic deletion fails, the runner exits non-zero and prints the exact temporary table name for manual deletion. Check the DynamoDB console immediately. Do not use a production account, production table, or real user data.

## Running the suite directly

The integration test is skipped unless `SOLACEO_DDB_INTEGRATION_TABLE` is set. Use the runner above so the endpoint, account guard and table lifecycle are handled consistently.

## Current environment blocker

At implementation time, the Mac's AWS CLI reports that its session has expired and requests `aws login`. Docker and a Java runtime are also absent, so DynamoDB Local cannot be started on this machine yet. The integration harness and test suite are implemented, but no real DynamoDB integration result is claimed until the runner executes against DynamoDB Local or the explicitly selected disposable AWS account.
