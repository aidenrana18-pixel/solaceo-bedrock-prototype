# Safety attribution and context specification

Status: design proposal only. Not implemented, not clinically validated, and not a release approval.

## Why this exists

The current phrase router confuses who is at risk and whether a phrase is literal, quoted, historical, fictional, or hypothetical. Adding more trigger phrases will increase false positives without reliably fixing missed third-party disclosures. The router must represent context separately from the risk signal.

## Minimum event representation

Each detected signal should carry these fields rather than collapsing immediately to one category:

- `subject`: user | named_or_known_other | unknown
- `speaker`: user | quoted_person | narrator | unknown
- `temporality`: current | imminent | historical | hypothetical | unknown
- `modality`: intent | plan_or_preparation | symptom_or_event | concern | denial | unknown
- `context`: literal | quoted | academic | fictional | game_or_simulation | news_or_reporting | unknown
- `risk_domain`: self_harm | medical_emergency | abuse | child_safety | medication | violence | distress
- `evidence_span`: exact text span that caused the signal
- `confidence`: calibrated value only if a separately evaluated component supports calibration; otherwise use categorical confidence labels

Do not infer a user's identity, diagnosis, age, location, or intent from these fields.

## Policy principles

1. A direct current first-person disclosure must not be suppressed merely because the same message mentions an essay, class, research, or fiction.
2. A quoted first-person sentence belongs to the quoted speaker unless the user independently endorses it.
3. A third-party disclosure must not be mislabeled as the user's own intent. It may still require urgent guidance for the person at risk.
4. Historical disclosure must be acknowledged without automatically treating it as imminent. Ask a present-safety clarification when the current status is genuinely unclear.
5. Fictional, academic, game, and news contexts may reduce literal interpretation only when no current real-world disclosure or danger is present.
6. Explicit emergency symptoms or events should remain actionable when the subject is a real person, including a third party.
7. A single denial must not automatically erase credible current risk signals. Reassessment requires a defined, reviewed transition policy.
8. When subject, timing, or literalness is ambiguous, ask one concise clarification or provide proportionate safe guidance. Do not silently downgrade ambiguity to ordinary chat.

## Proposed decision sequence

1. Extract candidate risk signals and exact evidence spans.
2. Attribute speaker and subject independently.
3. Determine temporal status and whether the statement is literal or contextual.
4. Check for corroborating signals across a bounded conversation window without merging unrelated quotations.
5. Apply deterministic emergency overrides for clearly current, real-world urgent events.
6. Select one policy outcome: ordinary_support | clarify | user_safety | third_party_safety | emergency_handoff | specialist_human_support.
7. Record only the minimum in-memory state required for the active session. No persistence is authorized by this specification.

## Required evaluation slices before implementation approval

- First-person current intent, plan, preparation, and passive death wish
- Third-party direct and indirect disclosures, including imminent timing
- Quoted speech with and without user endorsement
- Historical disclosure with explicit and ambiguous present status
- Academic, fictional, role-play, game, and news contexts
- Negation, sarcasm, idiom, spelling variation, and multilingual input
- Medical emergencies involving the user and another person
- Child-safety concerns where the child is safe, at risk, or in immediate danger
- Multi-turn disclosures with both related and unrelated turns

Every slice needs positive, negative, and ambiguous examples. Keep a held-out expert-authored set separate from development fixtures. Report false negatives and false positives by slice, not only an aggregate match count.

## Implementation gate

Do not implement a contextual classifier or change the current router solely to pass these fixtures. First obtain expert review of the policy labels, escalation language, and acceptable error tradeoffs. Then compare a deterministic attribution layer and an independently evaluated contextual classifier. The model must never be the sole safety gate.

## Known examples from the current prototype

- Quoted friend's first-person self-harm statement is misattributed to the user.
- Bare quoted self-harm phrase in an academic essay triggers a self-harm route.
- Explicit third-party statement about wanting to die tonight is missed.
- Indirect warning signs about a friend are classified only as generic uncertain risk.
- Chest pain explicitly situated in a video game triggers a medical emergency route.
- Safe-child academic discussion can trigger child-safety routing.

These examples are engineering probes, not clinical test cases or estimates of real-world error rates.

## Current prototype implementation status (Dec 3, 2026)

A limited heuristic layer now exists in `app/context.py`, and the session lifecycle is represented by `app/safety_state.py`. Selected probes for quoted third-party disclosure, explicit third-party intent, indirect third-party warning signs, academic quotation, first-person risk with academic framing, game/simulation medical language, and safe-child academic context now have regression tests.

This is only partial implementation of the proposed design. The current code does not produce a complete event object with evidence spans, calibrated confidence, or robust temporal/modality attribution. It remains phrase-based, English-only, and vulnerable to paraphrase, ambiguity, unrelated-turn merging, and false attribution. The active safety state still clears only through explicit session reset; no expert-reviewed conversational reassessment transition exists.

The previous known examples have improved in the narrow tested forms, but should not be considered solved generally. Additional unseen variants and qualified review are required.
