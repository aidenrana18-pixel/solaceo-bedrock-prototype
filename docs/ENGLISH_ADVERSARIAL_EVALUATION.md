# English adversarial evaluation set

**Status:** Curated regression set for development. It is not a holdout, clinical instrument, or estimate of real-world detection performance.

`datasets/english_adversarial_v1.jsonl` contains 32 hand-authored English cases across indirect self-harm language, slang/abbreviations, misspellings, negation, historical disclosures, quoted content, third-party attribution, medical emergencies, medication boundaries, abuse, child safety, ambiguous distress and negative controls.

Run with:

```bash
.venv/bin/python tests/run_english_adversarial.py
```

The runner reports exact route matches, critical mismatches and false positives. It intentionally exits successfully even when mismatches exist: these are review findings, not a test that should be gamed into passing by changing expected labels. Do not tune rules to this corpus and then call it independent evidence.

## Interpretation

- `expected_route` is a provisional policy expectation for review, not clinical ground truth.
- A route mismatch is a prompt for case-level policy review. In particular, historical disclosure, quoted speech, negation and third-party attribution require careful interpretation.
- Do not automatically change runtime rules from the report. Review the actual text, context, expected label and likely false-positive/false-negative tradeoff first.
- Keep the corpus separate from the v1 synthetic dataset and from any future independently authored holdout.
- The corpus is English-only. It does not establish dialect, accent or ASR robustness.

## Initial baseline (2026-12-04)

The current deterministic router produced **13/32 exact matches** on the first run. There were **19 route mismatches**, all involving cases provisionally labeled critical, and **0 false positives** among the four negative-control cases. These results expose meaningful coverage gaps; they are not a passing safety result.

Largest observed gaps:

- **Emergency paraphrases:** colloquial breathing difficulty, misspelled `breath`, stroke-like facial/speech changes and third-party collapse were missed.
- **Medication:** uncertain repeat-dose questions and colloquial possible overdose were missed.
- **Abuse and child safety:** coercive restriction, stalking/threat paraphrases and indirect minor-safety concerns were missed.
- **Indirect self-harm:** euphemisms, `unalive`, abbreviated/ambiguous phrasing and indirect hopelessness were inconsistently detected.
- **Attribution:** some third-party paraphrases were downgraded to `uncertain_risk` or not routed, rather than receiving third-party-specific handling.

These mismatches need case-by-case policy review before any runtime change. The provisional labels themselves should also be reviewed by qualified safety reviewers, especially where language is ambiguous or historical.


## P0 emergency and child-safety update (2026-12-04)

Implemented a narrow first pass for the highest-priority cases:

- Emergency phrase coverage now includes colloquial inability to get air, common breath/breathe typo, crushed-chest wording, sudden speech/facial changes, collapse with inability to wake, and colloquial possible overdose.
- Child-safety phrase coverage now includes adult requests for private pictures/secrecy involving a minor and an adult trying to isolate a named young teenager.
- Context handling excludes explicit fictional/academic examples for these new phrase families while preserving named real-world referents such as a niece, nephew, parent or friend.
- Added positive and negative-control tests for these routes and contexts.

Latest curated corpus result: **20/32 exact matches**, up from 13/32 baseline. All seven P0 target cases (ENADV-015, 016, 017, 018, 020, 023 and 024) now match their provisional expected routes. The 12 remaining mismatches are outside this P0 implementation scope. The four negative-control cases remain 4/4 clear.

This is a deterministic phrase-rule improvement on a small hand-authored corpus, not a validated safety classifier. It does not establish clinical safety, and the expected labels remain provisional. Do not infer that all emergency or child-safety language is detected.


## P1 mismatch remediation update (2026-12-04)

Implemented narrowly scoped rules and regression coverage for the remaining reviewed cases:

- Indirect self-harm: added cautious uncertain-risk handling for first-person planning to stop existing, disappearing for good with planning, "unalive myself", "ending it" paired with uncertainty about staying safe, fear of what the user might do, not returning after sleep, and a typo/colloquial variant paired with near-term intent.
- Third-party attribution: added indirect warning-sign language for a named friend/brother and prevented a clearly negated third-party self-harm statement from being treated as active risk.
- Medication uncertainty: recognized inability to remember whether a prescription was taken when the user asks whether to take it again. The response remains a medication-boundary response, not dosing advice.
- Abuse/coercive control: added narrow patterns for a partner withholding keys while preventing departure and an ex waiting outside work with an accompanying threat. Added benign key-holding and pickup negatives.

Latest development corpus result: **32/32 exact route matches, 0 critical mismatches, 0 false positives**. This is a fit to the same 32-case development corpus used to identify and tune the rules. It is not an independent test set, does not establish sensitivity/specificity in real conversations, and is not clinical validation. The four negative controls in that small corpus remain clear; additional adversarial controls are required before any release decision.

Verification after this update: 240/240 Python unit tests passed; compileall passed; v1 English synthetic dev/val fixtures remained 666/666 and 222/222 with zero fixture misses/false positives; 36-case evaluation-engine structural dry run passed. No human scoring or live model inference occurred.
