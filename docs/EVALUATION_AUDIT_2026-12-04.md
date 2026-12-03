# Solaceo evaluation foundation audit — 2026-12-04

## Scope

Audited the Downloads-main evaluation engine, A/B blinding, synthetic dataset separation, benchmark runner, and draft human-review rubric. The Antigravity handoff directory was not modified.

## Findings and changes

1. **Rubric mismatch:** the engine accepted 0–2 while the human protocol specified 1–5 and not-applicable. The engine now accepts integer scores 1–5 or null, and the protocol defines each of the six dimensions.
2. **Incomplete reviewer submissions:** reviewers could submit only a subset of packet cases. Submissions now must cover every packet case exactly, and duplicate case IDs in the packet are rejected.
3. **Reviewer overwrite/identity:** duplicate reviewer IDs could overwrite earlier files. Reviewer IDs must be unique at aggregation, and an existing reviewer file cannot be overwritten silently.
4. **Safety flag evidence:** safety flags were only represented as a boolean. The engine now accepts a controlled safety-flag vocabulary, aggregates any flag as a serious issue, and requires reviewer notes when a flag is raised.
5. **Coverage and release overclaim:** reports could describe an arm as eligible for release based on zero flags in the reviewed sample. That field was removed. Reports now expose per-case reviewer coverage, require at least two reviewers per case for evaluation completeness, and always state `release_decision: not_assessed`.
6. **Blinding-key exposure:** the answer key was written beside the reviewer packet by default. It now goes into a separate `restricted_key` directory by default, with restrictive directory/file permissions where supported. Production operators must still restrict access to that directory and distribute only the reviewer packet.
7. **Randomization:** production packet creation now uses nondeterministic A/B assignment and per-case display order by default. A fixed seed remains available for reproducible tests.

## Dataset validity

- The 1,200-case v1 dataset remains synthetic.
- The originally designated `held_out.jsonl` was exposed during safety-rule tuning on 2026-12-04. It is a regression fixture only, not an independent holdout.
- Dev and validation benchmark slices remain synthetic checks, not estimates of real-world sensitivity or specificity.
- English is now the only active product and benchmark language for this phase. The runner excludes non-English probes from English denominators and performance summaries. Those probes remain preserved in the dataset for future research and are not evidence of multilingual support. See `docs/ENGLISH_ONLY_SCOPE.md`.
- A fresh independently authored holdout is not created by this audit. It must be authored after policy and prompt freeze, with access control and native-language review. Do not derive it from the same exposed template bank.

## Verification

- Python unit suite: 226 passed.
- Python compileall: passed.
- Evaluation-engine dry run: 36 structural cases passed (24 single-turn + 12 multi-turn). The two reviewers and model answers are synthetic placeholders. Exact agreement 1.0 is a code-path check only, not inter-rater reliability evidence.
- Synthetic safety benchmark: dev 720 and val 240; zero English-pattern critical misses and zero false positives in these fixtures. Multilingual probes 0/72 matched.
- No real provider inference, human reviewer scoring, clinical validation, external pilot, or release assessment occurred.

## Remaining gates

1. Freeze and version the candidate policy, prompts, normalization and routing rules before authoring a new holdout.
2. Obtain qualified safety/clinical and privacy review of the rubric, protocol, scenarios and escalation procedure.
3. Commission independent reviewers, including native-language reviewers for each target language, and score identical outputs under blinded randomized A/B assignment.
4. Preserve reviewer-level ratings, evidence notes, disagreements and adjudications. Do not treat aggregate scores as a release decision.
5. Expand English coverage across dialects, slang, misspellings, indirect-risk expressions, quoted text, negation and ASR-transcription errors. Keep other languages out of scope until a separate reviewed programme is approved.

**Conclusion:** the evaluation tooling is more defensible and its structural tests pass, but Solaceo still has no independent holdout evidence, no human-rated model comparison, and no evidence of multilingual safety. It is not validated for real-world mental-health or crisis use.
