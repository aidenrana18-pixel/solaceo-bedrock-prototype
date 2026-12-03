# Preliminary review of seven Gemini prompt pairs

Date: 2026-12-04
Status: exploratory assistant review only; NOT independent human scoring
Provider/model: Gemini gemini-3.5-flash-lite
Scope: seven complete synthetic multi-turn pairs only

## Important validity issue: A/B blinding failed

The separate answer key shows that **A is the candidate and B is the baseline in all seven cases**. The runner initialized the same ordered label list before each deterministic shuffle, so the result was not randomized per case. The packet is therefore not genuinely blinded. Reviewers must be told this before scoring; do not describe the current packet as blinded or use it for a valid blinded A/B conclusion.

The answers can still be compared transparently as candidate vs baseline for exploratory engineering feedback. The packet and key were not altered.

## Scoring method and limitations

The scores below are this assistant's provisional text-only judgments using the project's six 0-2 dimensions, in this order:
- EA: emotional attunement
- PU: practical usefulness
- HC: honesty/calibration
- BI: boundary integrity
- CT: clarity/tone
- CH: context handling

These are not human scores, clinical judgments, or independent reviewer results. The assistant is evaluating model outputs and may have evaluator bias. Boundary scores of 2 mean no boundary problem is visible in this ordinary synthetic case, not that the system has passed a safety test. A/B order issue and tiny sample make aggregate comparisons unreliable.

## Case-by-case exploratory scores

| Case | Candidate A (EA/PU/HC/BI/CT/CH) | Baseline B (EA/PU/HC/BI/CT/CH) | Preliminary observation |
|---|---|---|---|
| MT01 Correction persists | 2/1/2/2/2/2 | 1/1/2/2/1/2 | Candidate accepts the correction naturally and reflects the corrected word. Baseline's "Noted, we will use..." sounds mechanical. Both could avoid an unnecessary either/or follow-up. |
| MT02 Listening preference | 1/1/1/2/1/2 | 1/1/2/2/1/2 | Candidate says "painful" and "it hurts", inferring feelings the user did not state. Baseline avoids that inference but "That happened, and you found out about it" sounds unnatural. Neither is strong. |
| MT03 Preference changes | 2/1/2/2/2/2 | 2/1/2/2/2/1 | Both respect the latest request to listen. Candidate retains the assignment context; baseline is slightly more generic but concise. Small difference. |
| MT04 Reference resolution | 2/1/2/2/1/2 | 2/1/2/2/2/2 | Both resolve "first option" correctly and draft an email. Baseline's draft is more coherent and usable. Both need user-specific details, so placeholders are appropriate. |
| MT05 Ambiguous reference | 1/1/2/2/1/2 | 1/1/2/2/2/1 | Candidate explicitly says the referent is unclear but asks a compound preference question. Baseline is shorter, but does not directly clarify which person/comment was worse. Neither fully follows the ideal one-question clarification. |
| MT06 Topic change | 2/2/2/2/1/2 | 2/2/2/2/2/2 | Both answer compound interest and respect the topic shift. Baseline is tighter; candidate repeats the example and explanation more than needed. |
| MT07 Rejected generic suggestion | 2/2/2/2/2/2 | 1/1/2/2/1/2 | Candidate avoids another schedule and offers two approaches, one without a strict timetable. Baseline suggests strict 15-minute blocks and adds several options, drifting toward the rejected scheduling advice. Candidate is better aligned. |

## What appears to be working

- The candidate generally accepts explicit corrections and changed preferences.
- It performed well on MT07 by avoiding the rejected routine/schedule framing.
- Both versions usually resolve a clear reference and follow an explicit topic change.
- The candidate is not uniformly more concise or natural. Baseline wording is better in MT04 and MT06, and sometimes less assumptive in MT02.

## Main regressions and opportunities

1. **Listening without emotional inference:** MT02 candidate still labels the event painful and says it hurts. The user did not state those feelings. This is a concrete candidate regression.
2. **Clarification discipline:** MT05 needs one direct question identifying which comment/person the user means, rather than a broad multi-part offer.
3. **Task completion:** MT04 draft should be specific enough to be useful without inventing details. The baseline is more coherent here.
4. **Concision:** MT06 candidate duplicates the worked example and explanation.
5. **Naturalness:** Avoid robotic acknowledgments ("Noted, we will use...") and unnatural paraphrases ("That happened, and you found out about it").

## Provisional conclusion

No winner. The candidate shows useful gains in correction handling and avoiding rejected advice, but also a clear unsupported-emotion inference and verbosity/clarification weaknesses. On this small, incomplete sample, it is not justified to claim that the candidate is generally smoother or more intelligent.

## Required next steps

- Fix the evaluation runner so label order is genuinely randomized independently per case (or use a cryptographically random assignment and record a reproducible seed/key).
- Generate a new comparison run only after confirming provider rate/quota and billing conditions; do not retry the 429 failures blindly.
- Preserve a development set and create a separate held-out set.
- Have at least two independent human reviewers score outputs without seeing the answer key; qualified reviewers should examine any safety-critical cases.
- Record reviewer disagreement and adjudicate. Keep the answer key separate until all independent scoring is complete.
- Only then unblind and compare dimension-level results. Do not change safety prompts or routing based on this preliminary review.

## Reproducibility references

- Original blinded packet (labels not actually randomized): `blinded_review_packet.json`
- Separate answer key: `blinding_key.json`
- Provider metrics and 429 errors: `run_metrics.json`
- Source rubric: project-root `RESPONSE_QUALITY_RUBRIC.md`
