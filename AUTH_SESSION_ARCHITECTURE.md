# Anonymous access and session architecture

## Selected public prototype boundary
- The browser chat route is anonymous. No account, sign-in, or registration is required.
- API Gateway HTTP API does not attach a JWT authorizer to `POST /chat`. CORS allows the Solaceo website origin, while route throttling also applies to non-browser clients.
- Lambda derives a pseudonymous principal from API Gateway's trusted `requestContext.http.sourceIp`, normalized as an IP address and HMACed with the private history-signing secret. Client-supplied forwarding headers and user IDs are ignored.
- The raw IP is not written to the quota table or application logs. The quota store hashes the pseudonymous principal again.
- Per-IP quotas are 10 requests/minute and 100/day. API Gateway route throttling is 2 requests/second with a burst of 4. These are abuse controls, not a spending cap.
- Users sharing a NAT share the same quota. If a visitor's public IP changes during a conversation, the signed session may no longer verify and they may need to start a new conversation.
- Conversation history remains client-held and HMAC-signed. No public transcript write path or Lambda permission to write to the legacy owner transcript table remains.

## Implementation
- `app/lambda_handler.py`: derives the anonymous principal from trusted API Gateway source IP and verifies/signs the client-held history.
- `app/history_signing.py`: loads the private signing secret and protects history integrity and principal binding.
- `app/rate_limit.py`: applies transactional minute/day quotas and per-session concurrency leases.
- `frontend/cloud-client.js`: sends messages without bearer credentials and keeps the signed history bundle in browser memory.
- `template.yaml`: exposes `/chat` without a route authorizer while preserving throttling, quotas and the signing secret.

## Identity resources retained but unused
The existing Cognito user pool, domain, client and owner group remain in the CloudFormation stack to avoid deleting the existing owner identity or making a destructive infrastructure change. They are not used to authorize the chat route. No registration or sign-in UI is provided. They can be removed in a separately reviewed cleanup after confirming they are no longer needed.

## Privacy and operational limitations
- The API is publicly reachable without login. CORS is not authentication and does not prevent direct API clients.
- IP-derived identifiers are pseudonymous personal data, not anonymous in an absolute sense. They are protected with a secret-keyed HMAC and are used only for quotas/session binding.
- IP quotas can affect households, workplaces, schools and mobile-carrier NATs.
- API Gateway throttling and per-IP quotas do not prevent distributed abuse. A production launch needs a WAF/rate-based rule, budget guardrails, abuse monitoring and a privacy review. The current monthly AWS budget is an alert, not a hard spending cap.
- Bedrock Runtime access is a separate AWS account entitlement. Removing the login requirement does not fix a provider-side model-access block.
- Solaceo is an experimental support prototype, not a therapist, emergency service or clinically validated product. Do not enter real personal, medical or mental-health information.
- Never deploy to production or process real users until safety, privacy, legal, security, load and provider reviews are complete.
