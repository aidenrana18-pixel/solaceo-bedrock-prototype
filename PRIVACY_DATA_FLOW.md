# Solaceo privacy data-flow inventory

**Status:** Engineering inventory for review, not a privacy notice, legal opinion, or completed privacy impact assessment.
**Data rule:** Synthetic test content only. No provider is approved for real mental-health data.

## Current data flow

1. User enters text in the browser or mobile client. The UI requires a self-attested 18+ confirmation and synthetic-only acknowledgement.
2. The user may explicitly select Australia as the crisis-resource region. No country is inferred from IP address, device settings or message text.
3. The client holds the bounded conversation in volatile memory.
4. Local preview sends the current message and an ephemeral session cookie or mobile session ID to the loopback/private preview server. The server keeps bounded in-memory conversation, voice and safety state.
5. The cloud client sends the current message and a bounded, signed conversation-history bundle to the authenticated API. The user must carry an adult-confirmation field.
6. API Gateway validates the configured JWT. Lambda validates the request and signed history, then applies the shared deterministic safety pipeline.
7. Rate-limit and concurrency metadata may be stored in DynamoDB. Conversation text is not written to a transcript database by the application.
8. If the safety pipeline allows generation, the bounded prompt/context is sent to the explicitly selected provider. Bedrock is the default; other adapters remain opt-in for synthetic evaluation.
9. The response returns with no-store headers. Client may display it in volatile memory.
10. Reset clears local session state or the client-held signed history bundle. Local session expiry/process exit also clears volatile state.

## Data inventory and current status

| Data | Intended location | Current status |
|---|---|---|
| User message text | Client memory, request memory, provider request if generation is enabled | Volatile application state; never use real data |
| Conversation history | Client memory and bounded request payload | Client-held; signed on cloud path; not a durable transcript store |
| Adult confirmation | UI state and request payload | Self-attested only; not identity-verified |
| Crisis-resource region | UI state and request payload | Explicitly user-selected; AU is the only approved locale |
| OIDC access token | Mobile secure storage / browser tab memory | Cloud client requires manual token entry; no interactive OIDC sign-in |
| Pseudonymous account key | Lambda memory / quota metadata | Used by cloud request controls |
| Request quota/concurrency metadata | DynamoDB | Defined in SAM; no production deployment |
| Local session state | Bounded in-memory maps | Idle/absolute expiry and capacity limits; cleared on reset |
| Safety route metadata | In-memory session state and signed cloud history category | No transcript persistence |
| Model prompt/context | Configured provider request | Provider-specific retention applies; no provider approved for real data |
| Application transcript logs | Nowhere | Prohibited; tests assert local access logging omits content |
| Product analytics | Nowhere | Not implemented |

## Provider handling

See docs/PROVIDER_PRIVACY_REVIEW_2026-12-04.md. Provider-side retention, abuse-monitoring logs, operational metadata and legal retention are outside Solaceo's in-memory reset mechanism. Clearing a Solaceo session does not establish deletion from a model provider or network intermediary.

## Deletion behavior and limits

- Local reset removes the conversation object and associated voice history/safety state for the local session.
- Closing a browser tab or mobile app does not immediately call the local Mac server reset endpoint. The server-side local-preview session remains in bounded process memory until explicit reset, 15-minute idle expiry, 2-hour absolute expiry, or server process exit. Client-side copies are cleared when the client process/tab ends.
- Mobile reset removes the local session mapping; cloud reset clears the client-held signed-history bundle and rotates the session identifier.
- The cloud request path does not maintain a durable conversation transcript database.
- Application state deletion does not delete provider-side safety/abuse logs, operating-system diagnostics, network telemetry, backups outside application control, or copies a user has saved elsewhere.
- Do not promise complete deletion from providers until their exact contract and technical behavior have been verified.

## Required before real-user exposure

1. Complete a privacy impact assessment for each launch jurisdiction.
2. Verify the exact provider terms, retention mode, region, subprocessors, support access and deletion behavior.
3. Confirm no request-body logging or transcript capture in API Gateway, Lambda, CloudWatch, provider consoles or monitoring.
4. Define retention and deletion schedules for metadata, logs, backups and provider records.
5. Add and pass end-to-end deletion tests for every application-controlled store.
6. Obtain independent threat-model review and penetration testing.
7. Obtain legal/privacy review of the age policy, intended use, privacy notice and provider contracts.
8. Keep real user and sensitive data disabled until all approvals are recorded.
