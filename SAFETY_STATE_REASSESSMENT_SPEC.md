# Safety-state reassessment proposal

Status: design only. Not approved for implementation or public use.

## Problem

The current prototype keeps a safety response active until explicit session reset. This prevents a later ordinary message or denial from silently clearing a risk route, but it can trap a user in an irrelevant response after the situation changes. Conversely, clearing on one denial could dismiss ongoing danger.

## Proposed states

- `clear`: no active safety route.
- `active`: a safety route is active and model generation is blocked.
- `reassessment_pending`: a reviewed policy has determined that asking a concise present-safety question is appropriate. This is not the same as clearing risk.
- `human_or_emergency_handoff`: the situation requires human, emergency, or specialist support guidance.

## Proposed transition principles

1. A new higher-priority emergency signal escalates immediately, regardless of current state.
2. A routine message does not clear an active route.
3. A denial alone does not clear an active route.
4. A user saying that a past event has resolved may permit a carefully worded present-safety check, but must not itself clear the route.
5. The reassessment question must distinguish immediate danger, current intent, plan/preparation, access to means, and whether the concern is about the user or another person. Avoid a long interrogation; ask only what is needed for the next safe action.
6. If the answer is ambiguous, contradictory, or indicates current/imminent risk, remain active or escalate.
7. If the answer clearly indicates no current danger, no current intent or plan, and the original concern is no longer active, a reviewed policy may return the conversation to ordinary support while preserving a minimal in-memory audit marker. Whether this is appropriate depends on expert review.
8. Never use a model-generated interpretation as the sole authority to clear or downgrade a safety state.
9. Provide a visible way to reach human or emergency support regardless of the state.
10. Session reset is not a substitute for an actual safety reassessment.

## Required review before implementation

- Crisis-service professionals and lived-experience reviewers must approve wording and transition thresholds.
- Define separate policies for self-harm, third-party risk, abuse, child safety, and medical emergencies.
- Validate false-clear and false-escalation rates using an independently authored, held-out test set.
- Test ambiguous answers, sarcasm, language variation, silence, abrupt topic changes, and repeated reassurance-seeking.
- Review privacy implications of any state markers. The current prototype stores only in process memory; do not add persistence.
- Document the rationale and version of each approved transition.

## Current implementation

The code currently supports `clear` and `active`, explicit reset, and priority escalation. It does not implement `reassessment_pending` or automatic clearing. This is deliberate: no expert-reviewed reassessment policy exists yet.
