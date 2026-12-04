# Solaceo engineering hardening, 2026-12-04

## Changes implemented

### Local session safety
- Changed local in-memory session expiry to use a monotonic clock, avoiding wall-clock adjustments changing idle or absolute expiry behavior.
- Added an `RLock` around local session index expiry, capacity checks, creation, lookup, revocation and counting. This makes the bounded process-local index operations atomic under concurrent requests.
- Kept the documented boundary explicit: this store is for local preview only. Cloud sessions continue to use the DynamoDB conditional lease/version mechanism.
- Added a 24-worker concurrency regression test proving a store configured for three sessions never exceeds that capacity under simultaneous creates.

### Request parsing
- Strictly reject duplicate JSON object keys, including nested objects, to avoid ambiguous parser behavior where different components might interpret the same request differently.
- Reject non-standard JSON numeric constants such as `NaN` and `Infinity`.
- Added malformed-request regression cases for duplicate top-level keys, nested duplicate keys and non-standard numeric constants. These are rejected before authentication, safety routing or inference.

### Cloud session lease validation
- Centralized validation of the expected session version and reservation owner token before commit/release operations.
- Reject booleans as versions, negative/non-integer versions, and short/non-string reservation tokens before making a DynamoDB call.
- Reject boolean lease durations as well as out-of-range/non-integer values. Python booleans are integers, so the explicit rejection closes a subtle validation gap.
- Added regression tests that invalid commit/release parameters never reach DynamoDB.

### Monitoring and continuous integration
- Added an API Gateway HTTP API 5xx CloudWatch alarm scoped to the Solaceo API and `Prod` stage. It routes server-side failure notifications through the existing content-free SNS alert topic.
- Added a deployment-configuration regression test for the API 5xx alarm.
- Added pytest to the backend CI tool install and runs pytest as well as unittest discovery, so CI exercises both collection modes.
- Expanded repository-wide Ruff checks for syntax/import/name errors across app, tests, scripts and datasets. Existing deliberate dynamic import-path patterns and legacy compact test formatting are explicitly excluded from this narrow gate; the dedicated safety and API modules retain their stricter existing Ruff checks.

### General code hygiene
- Applied safe Ruff import-order, type-annotation and regular-expression flag modernization across the repository.
- Fixed a pytest root-level collection import in `tests/test_model_eval.py`.

## Verification performed

- `python -m pytest -q`: 340 passed, 5 skipped, 451 subtests passed.
- `python -m unittest discover -s tests`: 341 tests ran, 5 skipped, all others passed.
- Repository-wide Ruff core checks: passed.
- Existing stricter Ruff checks for safety pipeline, history signing, observability, crisis resources and API/conversation modules: passed.
- `pip-audit -r requirements.txt`: no known vulnerabilities found in the declared runtime dependency set.
- `sam validate --lint --template-file template.yaml`: valid SAM template.
- Python compileall and `git diff --check`: passed.
- Deterministic safety benchmark: English development 666/666 and validation 222/222 exact route matches, zero missed critical fixtures and zero false positives in those synthetic fixtures.
- English adversarial regression: 32/32 exact matches.
- Evaluation engine structural dry-run: 36 synthetic cases validated. This is not live model scoring.
- Evaluation set integrity check: schema and overlap checks passed; this does not establish an untouched, independently validated holdout.

## Limitations and release gates

- Five DynamoDB integration tests remain skipped in the local unit suite unless a disposable DynamoDB Local/AWS test table is provisioned. CI has a DynamoDB Local service job for these tests.
- Ruff's narrow repository-wide gate is not a claim of zero lint findings under every optional style rule. Some broad style findings remain intentionally unmodified pending review.
- Dependency audit covers the declared runtime requirements, not every isolated local evaluation/mobile toolchain.
- No production deployment, public exposure, live user-data processing, or model inference was performed as part of this hardening pass.
- These results do not constitute clinical validation, crisis-safety certification, or proof of model response quality.
- Independent human review and a newly generated, untouched holdout remain mandatory before any clinical or public pilot.
