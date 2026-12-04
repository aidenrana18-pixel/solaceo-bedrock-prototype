# Solaceo prototype privacy and security threat model

Status: initial engineering draft. Not a legal assessment, security audit, or privacy impact assessment.

## Data inventory
- User prompt text: held in process memory for the active conversation.
- Recent conversation turns: bounded deque in process memory; currently up to eight user/assistant turn pairs.
- Safety route: in-memory state for the active session. Once triggered, it remains active until explicit session reset.
- Model request: prompt and bounded history are sent to the configured Bedrock model when no safety route is active.
- Local logs: CLI intentionally avoids printing user prompts or raw provider exception messages.
- Persistent conversation database: none.
- Analytics/telemetry: no application-level conversation analytics implemented.

## Assets to protect
1. User text, including potentially sensitive mental-health disclosures.
2. Session context and safety-route state.
3. AWS credentials and model access.
4. Source code, test fixtures, and deployment configuration.
5. Integrity of safety routing and crisis guidance.

## Threats and mitigations
| Threat | Current mitigation | Remaining gap |
|---|---|---|
| Accidental local conversation retention | In-memory only; process exit clears session | OS swap, crash dumps, terminal scrollback, backups, and host-level telemetry are outside this app's controls |
| Provider request exposure | Only sends bounded history when generation is needed | Must review provider terms, region, retention, subprocessors, and account controls before real data |
| Secret leakage | No credentials in source; AWS SDK credential chain | Need secret scanning, least-privilege review, rotation process, and CI checks |
| Prompt injection / malicious content | Safety routing precedes generation; system boundaries | No dedicated prompt-injection evaluation or robust instruction hierarchy test suite |
| Unsafe model output | Deterministic output phrase filter | Phrase filters are incomplete; structured output validation and human-reviewed red-team set needed |
| Unauthorized endpoint access | SAM template uses AWS_IAM API Gateway auth | No deployment or penetration test; IAM authorization must be reviewed before any launch |
| Denial of service / cost abuse | No public endpoint deployed | Rate limiting, quotas, abuse controls, budget alarms, and concurrency limits not implemented |
| Data deletion ambiguity | No conversation persistence | Future product needs clear deletion semantics across logs, backups, support tools, and vendors |
| Child/teen privacy and safety | No public product | Age policy, parental/guardian issues, mandatory reporting analysis, and child-specific UX require expert legal review |
| Insider access | No app database or admin console | Future support/admin access requires role-based access, audit, and strict minimization |

## Data handling rules for this prototype
- Do not enter real personal, medical, crisis, or identifying information.
- Do not add application-level prompt logging, transcript persistence, analytics capture, or crash-report content.
- Do not add third-party analytics or monitoring SDKs without an explicit privacy review.
- Never put AWS credentials, tokens, or secrets in source files, test fixtures, or screenshots.
- Keep the existing restricted local project and all its data separate. Do not copy its datasets, weights, adapters, or user content into this prototype or cloud services.
- Do not deploy a public endpoint.

## Required pre-release work
1. Map every data flow, including mobile crash reports, push notifications, support tooling, backups, vendor telemetry, and model-provider processing.
2. Complete a privacy impact assessment for each launch jurisdiction and intended age group.
3. Establish a lawful basis, transparent notice, consent where required, retention schedule, deletion process, and user access process.
4. Review vendor data handling, model training use, abuse monitoring, data residency, subprocessors, and cross-border transfers.
5. Conduct threat modeling and independent penetration testing.
6. Define incident response, breach notification, vulnerability disclosure, and access review procedures.
7. Establish age restrictions and child-safety escalation processes with specialist legal and safeguarding advice.
8. Ensure safety, privacy, and legal review before collecting any real user data.

## Session risk-state behavior
A safety route is sticky for the active in-memory session and will keep the deterministic safety response active until the user explicitly resets the session. This avoids silently clearing a high-risk route because a later turn omits the risk cue. It also creates a usability tradeoff: a user may remain in the safety flow after the immediate concern has passed. A public product must replace the prototype's blunt reset behavior with a carefully designed, expert-reviewed state transition that checks immediate safety without pressuring the user or abruptly dismissing risk.


## Additional request and output guardrails (Dec 3, 2026)
- Replaced the Lambda Function URL with an API Gateway REST endpoint using AWS_IAM authorization. Anonymous public invocation is not enabled.
- Added API Gateway stage throttling at 2 requests per second with burst 4, plus Lambda reserved concurrency of 2. These reduce burst exposure and bound simultaneous inference, but are not per-user quotas, a hard monthly spending cap, or a substitute for account billing alerts.
- Added strict Bedrock response-shape checks: only a non-empty text block is accepted, and provider output above 4,000 characters is rejected. The output guard also rejects non-string and oversized values.
- Remaining controls before any deployment: verify API Gateway/IAM configuration in a deployed staging environment, add budget and billing alarms, define authenticated user identity and per-user quotas, abuse monitoring, incident response, and independent security review.
- No AWS resources were deployed during this change.


## Principal quotas and cost alerts (Dec 3, 2026)
- The API handler requires the authenticated `requestContext.identity.userArn` supplied by API Gateway. It does not accept a caller-provided identity field.
- Per-principal quotas are 10 requests per minute and 100 requests per UTC day. Quota counters are stored in DynamoDB with TTL; the application does not store message text in the quota table.
- The IAM principal ARN is transformed with SHA-256 before storage. This is pseudonymization, not anonymization: known principal names may be guessable, so table access remains sensitive and must be restricted.
- Quota storage failure fails closed and prevents paid model invocation. A rejected request returns HTTP 429.
- Important limitation: this is principal-level enforcement, not consumer-user identity. If a mobile/web backend uses one shared IAM role for all customers, all those customers share one quota. A proper consumer identity provider and mapping layer is still required before public multi-user access.
- Added an AWS monthly cost budget with required deployment parameters for a USD threshold and alert email. Notifications are configured for actual spend above 80% and 100%. AWS Budgets notifications are delayed alerts, not a hard spend cap and do not guarantee prevention of charges. SNS email subscription confirmation is required.
- No budget threshold or recipient was guessed, and no AWS resources were deployed.


## Operational monitoring and quota atomicity (Dec 3, 2026)
- The quota implementation now uses a single DynamoDB transaction for minute and daily counters. A failed conditional write prevents both counter updates, eliminating the previous partial-consumption behavior.
- Added CloudWatch alarms for Lambda Errors, Throttles, near-timeout Duration, DynamoDB ThrottledRequests, and DynamoDB SystemErrors. Alarms notify through the existing budget-alert SNS topic.
- Monitoring uses AWS service metrics only. Application-level message logging and transcript analytics remain prohibited.
- Alert thresholds are provisional; validate metric dimensions, SNS delivery, alarm costs, and escalation ownership in a non-production environment before deployment.
- No deployment, AWS resource creation, or model invocation was performed.


## Safety-hardening follow-up (Dec 4, 2026)

- Crisis resources now use per-locale approval. Only Australia is enabled, and the directory includes Lifeline 13 11 14 (24/7) plus emergency 000. Other locale records remain disabled until independently verified.
- Users explicitly choose the crisis-resource region. No IP/device-location inference is used for resource selection.
- The shared safety pipeline now reassesses the complete user-turn sequence while a safety state is active. A narrowly defined prior-warning plus later planning/preparation pattern escalates to a self-harm handoff.
- The safety pipeline fails closed if deterministic assessment raises an exception. It returns a fixed crisis fallback, activates the session safety state, records only a content-free error metric, and does not call a provider.
- Input matching uses NFKC, a bounded set of common Cyrillic lookalikes, and mixed-token leetspeak normalization. This is English-oriented heuristic matching, not validated multilingual detection.
- Browser, mobile and server APIs now require self-attested adult confirmation. This is not identity verification and is not a substitute for a jurisdictional age-assurance review.
- Application reset tests cover conversation, voice-history and safety-state removal. Provider-side logs and retention are outside the application's reset capability.
- Provider privacy review is recorded in docs/PROVIDER_PRIVACY_REVIEW_2026-12-04.md. No provider is approved for real mental-health data.
- The independent threat-model review, penetration test, clinical review and blinded human scoring remain outstanding.
