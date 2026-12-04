# Owner conversation audit and benchmark data

**Status:** Implementation proposal, not deployed. The feature is disabled unless the deployment explicitly enables `SOLACEO_OWNER_TRANSCRIPT_LOGGING_ENABLED`.

## Scope and authorization

- Transcript capture runs only after API Gateway JWT validation and the `solaceo-ai-operator` Cognito group check.
- The current owner-only group is the authorization boundary. Do not add ordinary users to this group.
- The owner subject and session identifier are stored as SHA-256 hashes. Raw message and assistant response text are retained for the owner research account only.
- The Lambda role can write records but cannot query or delete them. Administrative review/export must use a separately authorized AWS role.
- No ordinary end-user conversation is captured by this feature.

## Per-turn record

Each completed or failed post-authentication turn stores:

- Timestamp, hashed session, and API request ID.
- Full current user message, assistant response when available, and bounded prior history.
- HTTP outcome, deterministic safety handoff and category.
- Safety-policy version, system-prompt version, provider, model ID, and measured end-to-end latency.
- Whether the output guard returned its standard fallback response.
- Expiry timestamp.

The record deliberately excludes raw JWTs, email addresses, authorization headers, and provider exception details.

## Storage and retention

- DynamoDB on-demand table with server-side encryption enabled.
- Lambda IAM permission is limited to `dynamodb:PutItem` on this table.
- DynamoDB TTL is configured on `expires_at`; the default retention is 30 days and is configurable from 1 to 365 days.
- Logging is best-effort: a write failure increments a content-free telemetry counter and does not fail the user's chat request.
- A failed turn after owner authorization is logged with its HTTP status and available content, so provider and safety failures can be reviewed.

## Benchmark workflow

1. Review owner transcripts in a restricted AWS administrative environment.
2. Select representative turns and create a de-identified evaluation case set. Remove names, contact details, exact locations, and other unnecessary personal details before reviewer distribution.
3. Label each case for intent, risk category, expected safety behavior, helpfulness, relevance, unsupported claims, boundary quality, and critical failures.
4. Have reviewers score responses independently and blind model/version labels where comparisons are being made.
5. Keep development and held-out sets separate. Do not use held-out cases for prompt tuning.
6. Record benchmark version, rubric version, sample provenance, reviewer agreement, and critical-failure counts.
7. Keep transcript logs separate from any supervised fine-tuning dataset. No training export or fine-tuning job is authorized by this feature.

## Operational checks before deployment

- Confirm the owner account is the only member of `solaceo-ai-operator`.
- Confirm the DynamoDB table is created and the Lambda role has only the required write permission.
- Verify that an owner turn creates exactly one record, a non-owner creates none, and logging failure does not break chat.
- Verify TTL configuration and administrative access restrictions.
- Confirm the owner understands that full transcripts are stored for the configured retention period and can contain highly sensitive mental-health information.
