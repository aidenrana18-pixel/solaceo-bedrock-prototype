# Safety policy architecture

Status: research implementation. Not clinically validated and not approved for public use.

## Decision contract
`app/safety_policy.py` provides a structured `SafetyAssessment` with a version, decision, category, subject, speaker, temporality, context, evidence span, confidence label and optional deterministic response.

Decisions:
- `allow_model`: deterministic rules found no route. This is not a declaration that a person is safe.
- `clarify_safety`: ambiguous distress needs a direct present-safety check.
- `safety_handoff`: self-harm, third-party risk, abuse or medication pathway. Ordinary generation is blocked.
- `urgent_handoff`: possible emergency or child-safety pathway. Ordinary generation is blocked.
- `reject_input`: malformed or empty input.

## Pipeline boundary
1. Normalize and validate input.
2. Run deterministic high-confidence route checks.
3. Attribute subject/context and preserve exact evidence from an individual turn.
4. Produce a structured decision and policy version.
5. Only `allow_model` may proceed to generation.
6. Validate model output and apply output policy checks.
7. Record aggregate test outcomes only. Never log transcript content.

## Multi-turn state integrity
Client-held conversation history is a privacy-preserving way to provide context without storing transcripts on the server. It is not sufficient to preserve an active safety state: a modified client can omit earlier risk turns. Do not treat a client-supplied `safety_state` flag or unsigned token as authoritative.

Recommended production design: persist only minimal safety metadata in a dedicated DynamoDB table, keyed by a keyed digest of verified consumer identity plus a random session identifier. Store route category, policy version, activation time, escalation level, and expiry only. Do not store message text, evidence spans, inferred diagnoses, or raw identity. Require the server to atomically read/escalate active state on every request. A client must not be able to clear it by omitting history. Logout and explicit reassessment must use authenticated server operations; a reset must not silently erase an active handoff. Define a professionally reviewed reassessment flow before implementation.

This minimal state store is still sensitive health-adjacent metadata. It requires a privacy impact assessment, retention decision, access-control review, threat model, and legal review. No table is deployed by this project.

## Known limitations
- The current rule engine is phrase-based, English-only, and incomplete.
- Evidence spans are heuristic and may not capture all relevant context.
- Historical, quoted, indirect, multilingual and distributed disclosures require expert-authored held-out tests.
- The `allow_model` result means only that this ruleset did not match.
- No classifier probabilities are produced. `heuristic_unvalidated` must not be represented as confidence or clinical certainty.

## Required validation
Independent clinical and crisis-service reviewers must approve category definitions, escalation wording, false-positive/false-negative tradeoffs, test fixtures, and reassessment behavior. Native speakers must review each language. Penetration testing must test session tampering, state omission, replay and cross-account access.
