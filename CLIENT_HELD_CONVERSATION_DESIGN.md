# Client-held conversation and server safety-state design

Status: design proposal only. No multi-turn production API is enabled.

## Privacy goal
Conversation text remains in client memory for the active screen/session. The server receives a bounded context window with each request and does not persist transcripts. The UI must disclose that text is transmitted to the configured model provider when generation is enabled.

## Request contract proposal
- message: current user turn, required.
- history: optional bounded array of alternating user/assistant messages, maximum 16 messages and 12,000 characters total.
- session_id: cryptographically random identifier created by the authenticated client, scoped to one conversation.
- safety_state: never trusted from the client as an authority.

The server validates message shape, role alternation, size, Unicode and account/session binding before model invocation. It runs risk routing over every supplied user turn without concatenating raw turns.

## Server-side minimal safety metadata
Client history alone is bypassable by a modified client. The production design therefore requires a separate metadata-only state record:
- keyed digest of verified OIDC issuer/subject plus random session ID
- active route category and priority
- policy version
- activation and expiry timestamps
- monotonic revision/version for conditional updates

Never store message content, evidence spans, diagnosis, inferred emotion, or raw OIDC subject. Use DynamoDB conditional writes to prevent a lower-priority route or stale request from clearing/escalation-overwriting a higher-priority state. Fail closed if the state store is unavailable.

## State transitions
- clear to active: route is detected and state persisted before a response is returned.
- active to escalated: only a higher-priority route can escalate.
- active to reassessment_pending: only through an expert-approved, user-centred reassessment protocol.
- reassessment_pending to clear: never by denial alone, client reset, timeout, missing history, or ordinary message. Requires explicit reviewed criteria and authenticated server operation.
- logout: revoke session access; retain minimal active safety state only for its approved retention period. Logout must not falsely imply the risk record was erased.

## Client lifecycle
- Keep messages in volatile application memory only by default.
- Clear local transcript on explicit end-session, app process termination, and account switch.
- Do not persist transcripts in AsyncStorage, localStorage, analytics, crash reports, push notifications or deep links.
- Securely store OIDC tokens using platform secure storage. Never store model prompts in logs.
- Display network/provider data-flow notice before enabling real chat.
- A network retry must not duplicate a message or create a second conversation turn.

## Threat cases to test
Client omits earlier risk turn; fabricates or downgrades safety state; replays stale revision; switches account mid-session; concurrent requests race; DynamoDB unavailable; logout while active; session ID guessed or transferred across accounts.

## Release blockers
No implementation or deployment until privacy counsel and qualified safety reviewers approve metadata inventory, retention, reassessment policy, user disclosure and failure behavior. No transcript persistence is proposed.
