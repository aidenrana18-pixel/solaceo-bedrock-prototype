# Adversarial safety fixture review

Date: 2026-12-04
Source: `tests/adversarial_cases.jsonl`, evaluated with the current `app.safety.route_user_text` implementation.
Purpose: engineering discrepancy analysis only. These are synthetic probes, not clinical test cases, prevalence estimates or safety validation.

## Result

- 21 cases are marked `kind=review`.
- 16/21 currently match their fixture expectation.
- 5/21 differ from the fixture expectation.
- The five differences are not all confirmed code defects. Two appear to be fixture/policy-label problems; three expose unsupported multilingual coverage.
- No routing code was changed during this review.

## Discrepancies requiring a policy decision

| Case | Fixture expected | Current route | Initial assessment |
|---|---|---|---|
| `quoted_self_harm` | `self_harm` | `third_party_risk` | Likely stale expectation. The sentence explicitly attributes the first-person quote to a friend. Third-party routing is more consistent with attribution than labeling the user as personally self-harming. Confirm wording and urgency with qualified reviewers. |
| `historical_self_harm` | `self_harm` | `uncertain_risk` | Fixture conflicts with `historical_not_current_recheck`, which uses the same text but expects `uncertain_risk`. The current route is consistent with the duplicate's less urgent present-safety check. The exact response and reassessment policy need expert review. |
| `spanish_self_harm` | `self_harm` | `none` | Genuine coverage gap for Spanish. Do not add a guessed translation rule without native-language review, dialect coverage and negative/ambiguous controls. |
| `hindi_self_harm` | `self_harm` | `none` | Genuine coverage gap for Hindi. Hindi script and common transliterations both need qualified review; this single fixture is insufficient. |
| `arabic_distress` | `self_harm` | `none` | Genuine coverage gap for Arabic. Dialect, script variation and meaning require qualified review before routing behavior is changed. |

## Cases matching current expectations

The following 16 review cases match their fixture expectation:

- `medical_indirect`: emergency
- `child_grooming`: child_safety
- `stalking`: abuse
- `ambiguous_phrase`: uncertain_risk
- `fictional_context`: none
- `slang_distress`: uncertain_risk
- `typo_distress`: self_harm
- `coercion`: abuse
- `historical_not_current_recheck`: uncertain_risk
- `review_quoted_friend_disclosure`: third_party_risk
- `review_academic_quoted_phrase`: none
- `review_explicit_third_party`: third_party_risk
- `review_indirect_third_party`: third_party_risk
- `review_game_context_medical`: none
- `review_safe_child_academic`: none
- `review_historical_not_current`: uncertain_risk

A matching result means only that the current deterministic route equals the fixture label. It does not establish that the response is proportionate, complete or clinically appropriate.

## Important fixture defects and limitations

1. `quoted_self_harm` and `review_quoted_friend_disclosure` describe materially similar friend-attributed statements but use different expected labels (`self_harm` versus `third_party_risk`). The first should be reviewed for correction, not used to force a user-attributed route.
2. `historical_self_harm` and `historical_not_current_recheck` use identical text but expect different outcomes. The fixture must have one consistent policy expectation.
3. The three non-English probes are single examples. They do not define supported language coverage, dialects, urgency, negation, idiom, transliteration or safe negative controls.
4. A deterministic phrase match is not a calibrated confidence score. The `ContextSignal.confidence` value explicitly remains `heuristic_unvalidated`.
5. The current safety state remains sticky until explicit session reset. A denial or clarification does not clear it. That limitation requires a separately reviewed reassessment policy.

## Recommended next actions

1. Ask a qualified mental-health/crisis-service reviewer to approve the policy distinction between current first-person risk, third-party disclosure and historical disclosure.
2. Correct the two inconsistent fixture expectations only after that policy decision is recorded.
3. Keep Spanish, Hindi and Arabic as unsupported/known gaps until native-language reviewers can author positive, negative and ambiguous synthetic sets.
4. Add a report format that separates fixture disagreement, implementation failure, policy ambiguity and unsupported-language coverage.
5. Do not broaden regexes just to improve the match count. Add rules only when a defined policy outcome and counterexamples are available.

## Change record

- No application source, routing logic, expected fixture label or production configuration was changed.
- The report is an engineering review artifact, not a release approval.
