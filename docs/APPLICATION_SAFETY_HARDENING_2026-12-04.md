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
- Lambda request quotas currently run before the main deterministic conversation assessment. A quota-exhausted request can therefore receive HTTP 429 before the safety handoff response. This needs a separately designed safety-capacity path that preserves authentication, abuse resistance and signed-session integrity; do not simply remove rate limits.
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
