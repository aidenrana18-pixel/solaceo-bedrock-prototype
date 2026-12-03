# Consumer identity architecture

Status: design and unit-tested claim-validation helper only. This is not an implemented login system and is not approved for public use.

## Proposed trust boundary
1. A dedicated identity provider handles sign-up, sign-in, MFA/recovery, and account lifecycle. Provider selection remains open. Do not build custom password handling.
2. The provider issues short-lived OIDC access tokens.
3. API Gateway JWT authorizer or trusted middleware verifies signature using published JWKS, permits only explicitly configured algorithms, validates issuer/audience/expiry/not-before, and handles key rotation. Reject unsigned tokens, unknown keys, malformed tokens, and inappropriate token types.
4. Application code receives claims emitted by that trusted verifier. Never decode a bearer token and trust its payload.
5. Validate issuer, audience, expiry, not-before, and non-empty subject at the application boundary. app/consumer_identity.py is a pure helper for already-verified claims, not a JWT verifier.
6. Derive a stable internal consumer key from exact issuer + subject. Do not use email as a key. SHA-256 is pseudonymization, not anonymization.
7. Use the internal key for quota partitioning and account-scoped controls. Keep identity separate from message content. Do not store raw tokens, names, email, subject, or message text in quota records or logs.
8. The client must never choose or submit its own internal consumer key. Reject caller-supplied user_id, sub, or quota partition keys.

## Data minimization
- Identity provider: minimum account/recovery data required by the chosen provider, subject to its terms and Solaceo privacy notice.
- API/application: verified issuer + subject in memory only long enough to derive the internal key.
- Quota store: pseudonymous consumer key, time-bucket counters, expiry only.
- Conversation store: none in this prototype.
- Logs/telemetry: operational counts and error categories only. Never log authorization headers, tokens, claims, user text, safety evidence, prompts, or responses.

## Account lifecycle and deletion
- Deletion must revoke/disable provider access and delete or expire all Solaceo records keyed to the internal key, including quotas and future preferences. Define backup/TTL windows before launch.
- Document export and deletion semantics before collecting user data.
- Disclose which party controls each data store. Do not promise deletion from provider systems.
- Subject changes or account migration require a controlled, audited mapping process. Never silently merge accounts based on matching email.

## Quotas and abuse controls
- Replace AWS-principal quotas only after a trusted JWT authorizer is deployed and integration-tested.
- Keep infrastructure throttling and Lambda concurrency limits as independent backstops.
- IP throttling requires a documented privacy/retention policy; IP addresses are personal data in many jurisdictions.
- Shared devices and account recovery need abuse review. Rate limits must not block access to crisis resources.
- Current 10/minute and 100/day values are engineering defaults, not validated product policy.

## Decisions before implementation
- Identity provider and region/data residency.
- Token format, issuer, audience, algorithm allowlist, key rotation, revocation, and session lifetime.
- Passkeys/social/email sign-in support.
- Account recovery and compromised-account process.
- Data controller/processor roles, retention, deletion, export, consent, age restrictions, and applicable privacy law.
- Threat model for enumeration, credential stuffing, token theft, replay, shared devices, and denial of service.
- Independent security review and end-to-end authorizer tests.

## Explicit non-goals
- No custom password database.
- No client-generated identity or trust in unverified claims.
- No email/name in chat or quota table.
- No change to current AWS IAM endpoint in this step.
- No AWS deployment, paid resources, provider registration, or cross-region processing.

## Release gate
This design does not authorize public chat. Public use remains blocked on real authentication/authorization, independent security review, clinical/safety review, crisis-service review, privacy/legal review, age policy, and incident response.
