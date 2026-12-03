# Solaceo safety architecture improvements

## Implemented in the Downloads main project

- app/safety_pipeline.py is the shared deterministic input/output gate used by the in-memory Conversation and stateless Lambda core. It does not call a second model classifier and does not introduce another provider transmission.
- Local transcript precheck and output-check endpoints now call the same policy boundary. When model inference is disabled, web and mobile chat use Conversation.preflight to persist a deterministic safety handoff and its escalation state without invoking a provider. Ordinary chat remains blocked until inference is explicitly enabled.
- Lambda supports optional client-held history authenticated with HMAC-SHA256. The signature binds canonical history, authenticated principal, session ID, monotonically increasing history version and safety category. History roles, length, message count and total size are validated. Tampering, unsigned history and unavailable signing keys fail closed.
- A separate DynamoDB session-version record prevents replay of an older signed history. Its key hashes both the verified principal and session ID, stores only a version counter and two-hour absolute TTL, enforces expiry in the conditional write rather than relying solely on DynamoDB's asynchronous TTL deletion, and does not store chat content. The version is conditionally advanced after a complete response has been generated and signed. Concurrent requests can both perform inference, but only one can commit a given version; the loser receives HTTP 409. This race can waste one provider call but cannot commit two competing histories.
- The safety category is included in the signed envelope and restored into the deterministic SafetyState on the next Lambda request. It remains active through ordinary turns, escalates to higher-priority categories, and can be cleared only by starting a new session. Trimming old chat turns therefore cannot silently erase an active handoff.
- Lambda can bootstrap a new signed session using an empty history and a client-generated session ID. Each successful turn returns updated history, version, safety category and signature. A fresh session starts with no inherited risk state. The bounded Lambda request body limit is 60 KB to accommodate UTF-8 expansion while retaining the history character limits.

### Signed Lambda client protocol

- Bootstrap: send the message and a fresh random session_id. Do not send history, history_version or history_signature.
- Continue: send session_id, the exact returned history, history_version, safety_category and history_signature alongside the new message. Treat these fields as an opaque bundle; do not edit or reconstruct them.
- A successful response returns the replacement bundle. Use only the newest bundle for the next turn.
- HTTP 409 means another request advanced the session first. Do not retry with the stale bundle; retrieve the winning response if available or deliberately start a new session.
- Production signing keys are loaded from AWS Secrets Manager using a dedicated read-only IAM permission. Local development may set SOLACEO_HISTORY_SIGNING_KEY to a random value of at least 32 bytes. There is no ephemeral fallback key.
- Content-free telemetry uses bounded allowlisted labels and aggregate counters only. Lambda emits CloudWatch Embedded Metric Format counters for turns, safety handoffs, output blocks, provider errors and fallbacks. No transcript, user ID, session ID or free-form provider reason is emitted.
- SSE transport now emits small delta frames only after the complete model response has passed the output guard. The final done event remains authoritative. This is post-validation chunked delivery, not incremental provider-token streaming.
- Crisis resource lookup requires an explicit locale and date-checks entries. The imported directory is marked review_required, so no service names or numbers are surfaced until a qualified owner independently verifies each entry against official sources and changes the approval status through review.
- CI now runs Ruff on the new modules/tests, pip-audit, Gitleaks, English adversarial regression, synthetic safety benchmark, evaluation-engine dry run, Python tests, TypeScript/Expo checks and SAM validation. Expo Doctor's appConfigFieldsNotSyncedCheck is explicitly disabled because this project intentionally tracks a native iOS project alongside app.json; native config must be kept in sync deliberately.

## Deliberately not activated

The Antigravity prototype's five-state clear -> elevated -> handoff -> reassessment -> step_down lifecycle was not copied as-is. Its implementation and Lambda persistence did not provide a sufficiently clear, tested resolution contract, and automatic clearing could resume ordinary model chat after a risk handoff. Solaceo therefore retains its fail-closed active state: it persists through ordinary turns, escalates to higher-priority routes, and clears only when the user starts a new session. A reviewed reassessment/step-down policy is still required before adding conversational resolution.

True incremental provider streaming is also not enabled. Current provider adapters return complete responses. Emitting partial tokens before a whole-response safety check would weaken the output boundary. The SSE transport chunks only text that has already passed the full output check.

## Deployment requirements

1. Create an AWS Secrets Manager secret containing a cryptographically random signing key of at least 32 bytes.
2. Supply its full ARN as the HistorySigningSecretArn SAM parameter.
3. Ensure the Lambda execution role can read only that secret. The template adds secretsmanager:GetSecretValue scoped to the supplied ARN.
4. For local development, set SOLACEO_HISTORY_SIGNING_KEY in the ignored local .env or process environment. Do not commit it.
5. The key is cached for the lifetime of a warm Lambda execution environment. Rotate it with a controlled deployment/restart plan; old signed client histories will fail verification after key rotation.
6. The existing rate-limit DynamoDB table now also stores hashed session-version counters. The Lambda role requires dynamodb:UpdateItem in addition to TransactWriteItems. Version records expire after two hours.
7. Do not set verification_status to approved in datasets/crisis_resources.json until every resource and operating-hours claim is verified from an authoritative source and reviewed.

## Remaining security and validation limitations

- The Lambda API remains stateless for chat content. History is client-held and HMAC-protected; DynamoDB stores only a pseudonymous session sequence counter and TTL.
- The local preview still stores conversation and safety state in process-local maps and is not shared between multiple server processes.
- Telemetry counters are aggregate and content-free, but operational alert thresholds still need calibration against real traffic. No CloudWatch alarm thresholds were added for safety counts because any single crisis handoff is not itself an infrastructure fault.
- The crisis directory is intentionally inactive pending review. The current generic safety responses remain the fallback.
- SAM lint passes. SAM build could not run on this Mac because Python 3.12 is unavailable locally and Docker is not installed; the GitHub CI build job runs with Python 3.12. Expo Doctor passes 19/19 enabled checks, TypeScript passes, npm audit reports zero production dependency vulnerabilities, and a generic iOS Simulator Xcode build succeeds.
- No provider-token streaming, clinical validation, qualified review of the newly integrated code, external pilot, or deployment was performed.
