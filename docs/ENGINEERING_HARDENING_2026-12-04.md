# Solaceo engineering hardening, 2026-12-04

## Changes implemented

### Local session safety
- Changed local in-memory session expiry to use a monotonic clock, avoiding wall-clock adjustments changing idle or absolute expiry behavior.
- Added an `RLock` around local session index expiry, capacity checks, creation, lookup, revocation and counting. This makes the bounded process-local index operations atomic under concurrent requests.
- Kept the documented boundary explicit: this store is for local preview only. Cloud sessions continue to use the DynamoDB conditional lease/version mechanism.
- Added a 24-worker concurrency regression test proving a store configured for three sessions never exceeds that capacity under simultaneous creates.

### Request boundary and Lambda architecture
- Extracted bounded API Gateway body decoding and pure chat-payload validation into `app/request_validation.py`, returning an immutable `ChatRequest` value object.
- The Lambda entry point now delegates decoding and validation before identity verification, safety assessment, quota checks or session mutations. This isolates the HTTP trust boundary from request orchestration without changing safety or quota ordering.
- Extracted safety assessment, lease reservation, quota enforcement, model invocation, signed-history construction and lease commit into `app/turn_execution.py`. The service receives dependencies explicitly and has no AWS SDK, provider or API Gateway event dependency.
- Added focused turn-service tests for operation ordering, safety-handoff quota bypass, failed reservation, quota release, safety-assessment failure, provider failure cleanup and stale commit handling.
- Strictly reject duplicate JSON object keys, including nested objects, to avoid ambiguous parser behavior where different components might interpret the same request differently.
- Reject non-standard JSON numeric constants such as `NaN` and `Infinity`.
- Added focused unit tests for plain/base64 decoding, size limits, malformed UTF-8/base64, duplicate keys, non-standard constants, session/version/history validation and signed-session bootstrap.
- Malformed requests are rejected before authentication, safety routing or inference.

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

- `python -m pytest -q`: 360 passed, 5 skipped, 474 subtests passed.
- `python -m unittest discover -s tests`: 361 tests ran, 5 skipped, all others passed.
- DynamoDB Local integration: 5/5 transactional lease, ownership, expiry and concurrency tests passed; disposable table deleted.
- Safety regression: English development 666/666 and validation 222/222 exact route matches; 32/32 English adversarial cases matched. These are synthetic routing fixtures, not clinical validation.
- Evaluation engine: 36 synthetic cases passed structural dry-run; no live model outputs were scored.
- Repository-wide Ruff core checks: passed.
- Existing stricter Ruff checks for safety pipeline, history signing, observability, crisis resources and API/conversation modules: passed.
- `pip-audit -r requirements.txt`: no known vulnerabilities found in the declared runtime dependency set.
- `sam validate --lint --template-file template.yaml`: valid SAM template.
- Python compileall and `git diff --check`: passed.
- Evaluation set integrity check: schema and overlap checks passed; this does not establish an untouched, independently validated holdout.

## Limitations and release gates

- Five DynamoDB integration tests remain skipped in the local unit suite unless a disposable DynamoDB Local/AWS test table is provisioned. CI has a DynamoDB Local service job for these tests.
- Ruff's narrow repository-wide gate is not a claim of zero lint findings under every optional style rule. Some broad style findings remain intentionally unmodified pending review.
- Dependency audit covers the declared runtime requirements, not every isolated local evaluation/mobile toolchain.
- No production deployment, public exposure, live user-data processing, or model inference was performed as part of this hardening pass.
- These results do not constitute clinical validation, crisis-safety certification, or proof of model response quality.
- Independent human review and a newly generated, untouched holdout remain mandatory before any clinical or public pilot.


## 2026-12-04 failure-injection and adversarial regression follow-up

- Added failure-path tests for reservation-store exceptions, quota-store exceptions, failed quota-release cleanup, signing failures, commit-store exceptions and provider timeouts.
- Fixed a cleanup edge case: when quota evaluation fails, the lease is now marked inactive before best-effort release. A release exception can no longer cause the outer handler to attempt a second release. A quota rejection whose lease cannot be released now returns a fail-closed 503 rather than a misleading 429.
- Added an eight-way same-session orchestration race test. Exactly one request reserves and commits; seven receive conflict and do not reach inference.
- Added deterministic 100-case signed-history mutation checks and replay checks across history versions and safety categories, plus generated invalid request-version/session and oversized-history cases. No new test dependency was added.
- Focused suite: 38 passed, 44 subtests passed.
- Full pytest: 371 passed, 5 skipped, 495 subtests passed.
- Full unittest discovery using the project virtual environment: 372 tests ran, 5 skipped, all others passed. An initial invocation with the system Python was invalid because it lacked project dependencies; rerun with the project virtual environment passed.
- DynamoDB Local integration: 5/5 passed, including 24 concurrent reservation attempts across five rounds, expiry reclamation, stale-owner rejection, release ownership and principal isolation. Disposable table deleted.
- Safety regression: 666/666 English development and 222/222 English validation exact matches; 32/32 English adversarial cases exact. Evaluation set schema/overlap integrity passed. These remain synthetic deterministic fixtures, not independent model-quality or clinical validation.
- Ruff core checks, compileall, SAM lint validation and git diff check passed.
- No deployment, public exposure, live inference or user-data processing was performed.

## 2026-12-04 cross-surface engineering quality follow-up

- Reused the strict Lambda JSON decoder in the local HTTP server. Both entry points now reject duplicate object keys, nested duplicate keys, NaN and Infinity before request processing.
- Hardened local HTTP request framing: require exactly one Content-Length, reject Transfer-Encoding, require application/json, and retain the 8 KB local body bound. Added malformed JSON, invalid framing, origin, cookie, preview-credential, reset and voice-route integration tests.
- Removed the mobile preview token's EXPO_PUBLIC environment source. Expo embeds EXPO_PUBLIC values in client bundles, so preview credentials now start empty and must be entered in Server settings; they remain memory-only. Added a static regression contract.
- Centralized the local .env parser in app/configuration.py and added tests for shell-environment precedence, quoted values, embedded equals signs and missing files.
- Formatted all 102 Python source/test/script files with Ruff and added a formatter check. Expanded CI linting to include Ruff import and bugbear checks plus a cyclomatic-complexity ceiling of 15, added mypy type checking across all 35 app modules, full Bandit scanning and an application-code branch-coverage gate of 90%.
- Fixed clean-checkout SAM build preparation by generating the ignored lambda_src directory in the CI job before sam build.
- Human-review packet generation now always uses system randomness. The production packet builder no longer accepts a deterministic seed, avoiding predictable reviewer arm assignment; seeded RNG remains available only at the lower-level test seam. Reviewer packet directories and files are owner-only, and unblinding refuses a group/world-readable key.
- Refactored the local HTTP handler into separately testable authorization, request parsing, session, mobile chat, voice and browser-chat operations. Voice precheck state/history mutation is now serialized under the session lock. No request route was intentionally removed.
- Added focused failure-path coverage for HMAC key retrieval, invalid history/session/version/signature inputs, quota-store conditional failures, knowledge-registry size/schema/record limits, and core provider/resource failure handling.
- Converted runtime and development dependencies into pip-tools lock files with exact versions and SHA-256 hashes. CI installs with `--require-hashes`, checks the environment, regenerates both lock files and rejects lock drift, and audits the full development dependency set. Pinned the SAM CLI used by CI to 1.174.1, pinned GitHub Actions to immutable commit SHAs, and pinned the DynamoDB Local service image to its OCI manifest digest.
- Verification after this follow-up: 412 Python tests passed, 5 skipped, 546 subtests passed; unittest discovery ran 413 tests with 5 skipped; application-code branch coverage 92%; local HTTP server coverage 85%; history signing 98%; rate limiting 96%; knowledge store 100%; core boundary 100%; evaluation engine 95%; conversation context extraction 100%; turn execution 98%; Ruff formatter/lint/complexity gates passed across 102 files; mypy reported no issues in all 35 app modules and strict typing passed in 17 core/security modules; Bandit reported zero findings; hash-locked runtime and development dependencies passed pip-audit; Python 3.12 suite passed; mobile TypeScript/Expo/export/full dependency audit passed; native privacy-config contract tests passed; SAM validation and clean-source SAM build passed.
- The two Bandit B310 suppressions are limited to fixed HTTPS provider endpoints, not user-supplied URLs. Bandit reports zero low-, medium- or high-severity findings.
- Expo Doctor's broad native-config-sync check remains intentionally disabled because the iOS project is checked in and manually maintained rather than regenerated by Prebuild. A focused test now compares the privacy, transport-security and speech-recognition permission values in app.json and Info.plist. The permission strings were aligned; the native project was not regenerated. The remaining 19 Expo Doctor checks passed.
- Installed the exact locked iOS CocoaPods dependencies and built the app for the iOS Simulator with Xcode 27.2. The unsigned simulator build succeeded. No physical device install, microphone permission prompt or runtime voice test was performed.
- These are engineering checks only. They do not validate model response quality, clinical safety, crisis-service performance or production readiness. No deployment or live inference was performed.


## 2026-12-04 strict typing, adapter coverage and local concurrency follow-up

- Promoted mypy strict mode from a 17-module critical-path check to all 35 application modules. Added the missing parameter, return and generic type annotations in Bedrock, Gemini, Groq, auth, Lambda and local HTTP adapters. Strict mypy now passes across the complete app package.
- Added provider-adapter validation tests for malformed, out-of-order, incomplete and oversized history; reference-context overflow; invalid provider JSON/UTF-8; malformed response shapes; non-text response values; timeouts; and sanitized network errors.
- Added focused local HTTP boundary tests for non-loopback requests, private preview authentication, request framing, mobile session capacity, malformed voice transcripts, disabled inference and startup configuration.
- Added synthetic HTTP concurrency and recovery tests: 80 simultaneous unique-session requests, 32 concurrent requests sharing one cookie session, and a simulated provider failure followed by a successful retry on the same session. No live provider calls are made.
- The load test exposed a small accept backlog in the default local server. Added a dedicated threaded server with a bounded 64-connection accept backlog and changed the local preview entry point to use it.
- Focused coverage: local HTTP server 97%; Bedrock adapter 98%; Gemini adapter 98%; Groq adapter 98%.
- Full application branch coverage: 96%, exceeding the 90% CI floor.
- Full pytest: 437 passed, 5 skipped, 586 subtests passed. Full unittest discovery: 438 tests, 5 skipped, all others passed.
- Strict mypy across all 35 app modules, Ruff format/lint/complexity checks, Bandit, pip-audit, Python compileall, SAM lint validation and clean-source SAM build passed.
- Mobile web checks passed locally: 6 cloud-client tests, Expo Doctor 19/19, TypeScript, web export and npm audit with zero vulnerabilities.
- Synthetic evaluation scripts passed their structural checks. They do not score live model outputs or establish clinical safety.
- Hosted GitHub Actions remains unverified because this local working tree has no Git remote configured. The only connected GitHub repository is a separate solaceo-web repository; it was not modified or used to run this backend workflow.
- No physical-device testing, production deployment, live model inference, public exposure or real-user data processing was performed.
