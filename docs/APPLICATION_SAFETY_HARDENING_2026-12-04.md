# Solaceo application and safety infrastructure hardening

Date: 2026-12-04
Scope: authoritative Downloads project only

## Objective

Harden the application and safety infrastructure around existing foundation-model adapters. This work does not train or fine-tune a language model and does not establish clinical safety or production readiness.

## Existing controls confirmed during audit

- Shared deterministic safety pipeline is used by the local conversation boundary and the serverless core.
- User text is normalized before routing; the safety matching view strips selected invisible formatting controls without changing model-bound text.
- Conversation history is bounded, role-validated and HMAC-signed for cloud sessions.
- Cloud identity is derived from API Gateway JWT-authorizer claims, not client-supplied identity fields.
- Cloud quotas and session sequence versions use conditional DynamoDB operations and fail closed on storage errors.
- Local preview state uses a bounded index with idle and absolute expiry, and removes related state maps when entries expire.
- Provider error bodies are not exposed; provider inference has fixed request timeouts and no automatic retries.
- Provider output is checked before delivery; voice sends confirmed text transcripts rather than raw audio.
- Crisis-resource directory remains disabled until entries receive independent verification and approval.

## Changes in this hardening pass

1. Gemini and Groq adapters now cap raw HTTP response reads at 128 KB before JSON parsing. Previously the final extracted text was capped, but the entire transport response could be read into memory first.
2. Mobile cloud-session cache now has a maximum of 20 entries, a 15-minute idle expiry and a two-hour absolute expiry. It refuses to start another cloud session when the cache is full rather than silently evicting a potentially active safety session.
3. Mobile session IDs now encode all 32 cryptographically random bytes, preserving 256 bits of entropy. The previous implementation retained one nibble per byte, yielding 128 bits.
4. Explicit safety-state reset now also resets its activation counter.
5. Added regression tests for raw provider response caps, mobile cache constraints and session-ID entropy contract, and reset bookkeeping.

## Verification

- Python unit suite: 282 tests passed after the changes.
- Python compileall: passed.
- TypeScript: passed after removing an obsolete stale-session set reference.
- Provider-specific tests: 18 passed.
- Mobile cache contract tests: 2 passed.

## Known limitations and unresolved engineering work

- Deterministic phrase-based safety routing and output checks are not validated classifiers and cannot guarantee detection of all crisis, medical, abuse, child-safety or prompt-injection scenarios.
- The ordinary paid-inference quota is now evaluated after deterministic safety preflight. API Gateway edge throttling and AWS availability remain outside this application-level ordering and can still prevent delivery.
- Signed-session sequence advancement occurs after model inference. Concurrent replay attempts can duplicate provider inference before one request loses the conditional sequence commit. A reservation/idempotency design is needed to avoid duplicate paid inference without making transient provider failures strand a session.
- Browser cloud mode and mobile cloud mode still use a developer token-paste bridge, not a production interactive OIDC authorization-code/PKCE flow with secure refresh-token lifecycle.
- API Gateway, Lambda, DynamoDB, Secrets Manager, budgets and alarms are described in infrastructure-as-code but have not been deployed or penetration-tested.
- The crisis directory is intentionally unapproved and does not surface its candidate phone numbers.
- Provider response caps do not replace provider-side retention review, contractual privacy review, DPA review or data-residency review.
- No live provider calls, AWS deployment, real user data, independent clinical review, safeguarding review or external penetration test occurred in this hardening pass.

## Operational position

This is a stronger research prototype, not a production mental-health service. Do not claim clinical validation, emergency-service capability, comprehensive safety, regulatory compliance or production readiness. Resolve the known limitations and complete independent human evaluation before any public pilot.

## Additional deployment wiring correction

A further review found that the SAM template configured Bedrock IAM/model settings while `app.provider` only accepted Gemini and Groq. The deployed Lambda would therefore not select the Bedrock adapter. This is now corrected:

- `bedrock` is an explicit supported provider, with no automatic vendor fallback.
- The SAM Lambda sets `SOLACEO_PROVIDER=bedrock` and reads `BEDROCK_MODEL_ID` from a parameter (default `amazon.nova-lite-v1:0`).
- Bedrock IAM permission is scoped to the selected foundation model in the actual CloudFormation stack region and partition, instead of a hard-coded `ap-southeast-2` ARN.
- Bedrock SDK connection/read timeouts are 3/16 seconds, aligned beneath the 20-second Lambda timeout, with one total attempt to avoid hidden duplicate inference.
- `.env.example` documents the optional local Bedrock provider and AWS SDK credential chain.
- Added provider-selection and deployment-template contract tests.

Verification for this correction: 17 provider/Bedrock/deployment tests passed and `sam validate --lint` passed. This is template validation, not a successful AWS build or deployment. The selected model must still be enabled and available in the chosen region.

## 2026-12-04 safety-priority and concurrent-turn reservation correction

### Safety-first quota ordering

- The Lambda now authenticates the API Gateway JWT, validates and verifies signed conversation state, and runs the deterministic safety preflight before consuming the ordinary paid-inference quota.
- When preflight returns a safety handoff, the Lambda returns that deterministic response without calling a model provider and without consuming the ordinary inference quota.
- This also applies to an already-active signed safety state, including a later escalation to a higher-priority category.
- Ordinary requests still require the normal minute/day quota. If quota enforcement is unavailable, ordinary inference fails closed. If quota is exhausted after a signed-session reservation, that reservation is released.
- The bypass does not remove API Gateway JWT authentication, API Gateway throttling, request-size limits or signed-session integrity. Lambda uses the account shared unreserved concurrency pool because this AWS account currently cannot allocate reserved concurrency while preserving the required 10 unreserved executions. API Gateway throttling, identity-provider outages, Lambda capacity limits, signing failures and AWS service outages can still prevent delivery; no system can promise emergency delivery through those failures.

### Concurrent turn reservations

- Signed-session requests acquire a DynamoDB conditional reservation before paid model inference.
- A reservation is bound to the hashed authenticated principal and hashed session ID. Only a SHA-256 digest of a fresh random reservation token is stored. No message text, transcript, model output or idempotency payload is stored.
- The default reservation lease is 25 seconds (bounded to 30 seconds), five seconds longer than the current 20-second Lambda execution timeout. This gives the invocation time to terminate before another request can reclaim the lease. The lease expires automatically after a crashed invocation.
- The cloud API now requires a session ID for every request, so callers cannot bypass reservation protection by omitting session context. A concurrent or replayed request with the same signed session version receives HTTP 409 before provider inference. Clients must start a new session after a 409.
- Successful responses are signed and then commit the reserved sequence. Provider errors, quota rejections and other caught failures release the reservation. If release cannot reach DynamoDB, the short lease expires.
- This prevents simultaneous duplicate inference and prevents a successfully committed request from being replayed. It is not mathematically exactly-once execution: if a process or network fails after a provider has completed inference but before the session commit is durable, a later retry after lease expiry may invoke the provider again. No response body is persisted to avoid storing conversation content.

### Verification

- Focused Lambda, core and rate-limit tests passed after implementation.
- New regression coverage verifies quota-exhausted crisis handoff (both new and already-active signed sessions), no provider invocation for handoffs, release on ordinary quota rejection, pre-inference reservation, competing-request rejection, token-hash storage, bounded lease, conditional commit and release.

### Operational boundaries

- The application-level safety path is prioritized over the paid-inference quota. API Gateway's edge throttle remains global and may still reject requests before Lambda executes.
- Safety bypass is only for deterministic non-model handoff responses. It is not an unmetered model-inference path.
- The reservation is a concurrency/sequence control, not a durable job queue or exactly-once provider transaction.

Final focused verification for this pass: 293 Python tests passed; 6 browser cloud-client tests passed; 13/13 Promptfoo local-harness probes passed; Inspect AI scored 32/32 route matches on the exposed synthetic regression corpus; Python compilation passed; SAM lint validation passed; scoped Ruff checks passed with existing broad-boundary exception-handling rules excluded. These are engineering regression results only, not independent safety validation.

Final scope refinement: the cloud Lambda now rejects requests without a session ID. Every accepted cloud turn therefore participates in signed-session reservation and sequence control; callers cannot omit session context to bypass concurrency protection. The browser and mobile clients already send session IDs. The API still requires a valid JWT and a configured signing secret for session bootstrap.

Final verification after this refinement: 292 Python tests passed; 6 browser cloud-client tests passed; 13/13 Promptfoo local-harness probes passed; Inspect AI 32/32 route matches on the exposed synthetic regression corpus; SAM lint, Python compilation, mobile TypeScript and scoped Ruff checks passed. No AWS deployment or live provider inference was performed.
