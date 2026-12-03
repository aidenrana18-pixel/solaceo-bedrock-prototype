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

## Verified local run: 2026-12-04

DynamoDB Local 1.25.1 was run in-memory on loopback port 8000 using a project-local Corretto 17 runtime. The disposable runner completed all five integration tests successfully and deleted its temporary table. The concurrency test performed five races with 24 simultaneous reservations each, with exactly one winner per race. No AWS resources, model providers, Lambda, API Gateway or real user data were used.

The integration run exposed a real DynamoDB serialization defect. `Table.meta.client` is the resource-wrapped client in this usage, so passing pre-serialized DynamoDB AttributeValue maps caused double-wrapping and validation failures. The production quota/session code now passes native Python values through the resource-wrapped client. The first-turn reservation path also no longer sends an unused `:expected` expression value. Unit expectations were updated accordingly.

Verification after the fix:

- 11/11 rate-limit unit tests passed.
- 5/5 DynamoDB Local integration tests passed, including 120 concurrent reservation attempts across five rounds.
- Full Python suite: 300 passed, 5 integration tests skipped in the ordinary suite because the dedicated runner owns their disposable table lifecycle.
- `compileall`, scoped Ruff, `sam validate --lint`, and `git diff --check` passed.

This is a local DynamoDB-compatible integration result, not an AWS account integration or deployment result. AWS CLI authentication was still expired; no AWS resources were created. Project-local Java/DynamoDB Local binaries are ignored by Git under `.local-tools/`.
