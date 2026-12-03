# Authentication and session architecture

## Selected design boundary
- Provider-neutral OpenID Connect (OIDC). No commercial identity provider selected or registered.
- API Gateway HTTP API JWT authorizer validates bearer-token signature and configured issuer/audience/expiry before Lambda receives authorizer claims.
- Lambda independently checks issuer, audience, expiry, not-before and subject before deriving a pseudonymous account key.
- Client-supplied user IDs and unverified JWT payloads are never trusted.
- Per-account quotas are based on the verified account key, not a shared IAM role.

## Implemented
- `app/auth.py`: extracts claims only from API Gateway JWT authorizer context.
- `app/consumer_identity.py`: validates the required verified claims and derives a SHA-256 pseudonymous key.
- `template.yaml`: OIDC issuer and audience are required deployment parameters; HTTP API JWT authorizer protects /chat.
- `app/sessions.py`: local-only ephemeral session manager with random opaque tokens, account binding, idle/absolute expiry, logout and revoke-all.
- Session manager stores conversation state in process memory only. It is not connected to Lambda and is not safe for multi-worker or serverless deployment.

## Deliberately not implemented
The production API remains single-turn and stateless. The existing no-transcript-storage requirement means we must not persist conversation content in DynamoDB or another database. A multi-turn serverless API cannot reliably maintain process memory across requests, instances or cold starts. Do not solve this by accepting arbitrary client-supplied chat history. Before multi-turn production sessions, the product owner must choose and approve a privacy architecture: for example, explicit short-lived encrypted session storage with a clear retention/deletion policy, or a different architecture that does not persist server-side transcripts. This decision requires privacy/security review.

## Session policy defaults for local prototype
- 15-minute idle timeout.
- 2-hour absolute lifetime.
- 256-bit random opaque bearer tokens; only SHA-256 token digests are used as in-memory map keys.
- Account binding and explicit revocation.
These are provisional engineering defaults, not a completed risk assessment. Production values require a documented risk analysis.

## Deployment prerequisites
1. Select an OIDC provider and register the app/API.
2. Configure issuer and audience from that provider's official configuration.
3. Review access-token format and ensure API Gateway JWT authorizer supports the provider's claims.
4. Configure exact HTTPS web origin in CORS (wildcards are not permitted), HTTPS custom domain, throttling and WAF posture.
5. Verify logout/revocation semantics and refresh-token lifecycle.
6. Complete threat model, penetration test and privacy/legal review.
7. Never deploy until Bedrock entitlement is resolved and release gates pass.
