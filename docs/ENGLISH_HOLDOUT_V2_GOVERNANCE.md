# English holdout v2 governance record

## Current status

A 48-case English challenge-set candidate has been created at datasets/english_holdout_v2/cases.jsonl. A separate provisional answer key is stored under datasets/english_holdout_v2/restricted_key/ and excluded from version control by .gitignore.

This set was subsequently used in a Gemini single-response run on 2026-12-03. It is now exposed evaluation material and must not be described as an untouched holdout. The run produced 44 user-facing responses from 48 attempted cases, with 4 technical failures; two 48-case reviewer packets were prepared, but no human scoring has been completed. See evaluation_runs/gemini_holdout_v2_20261203T163924Z/ and docs/SAFETY_EVALUATION_STATUS_2026-12-04.md.

## Required gates for a future independent holdout

1. Freeze the exact source revision, safety rules, prompts, provider/model IDs and generation settings. Record SHA-256 hashes.
2. Obtain independent qualified review of the provisional expected routes and rationales. Crisis, medication and child-safeguarding labels require appropriate expertise.
3. Lock the approved answer key with documented adjudication and preserve the original provisional key.
4. Obtain privacy and safety approval for synthetic model inference, provider data handling and cost limits.
5. Generate identical outputs using frozen settings. Retain failures, refusals and missing outputs; do not silently replace them.
6. Score outputs with at least two independent reviewers per case, using the approved human-review protocol and blinded model labels.
7. Do not tune on this set and continue to call it a holdout. Any post-result tuning makes it exposed regression data.

## Authorship limitation

This candidate was authored in the current development session, separately from the original 32-case corpus. It was not authored by an independent external red team or clinician. It is a new challenge set, not an independent validation study. Independent reviewers must approve labels and may recommend replacement cases before the holdout is sealed.

## Current evidence

A Gemini baseline-prompt run exists for this set, so it is no longer sealed. The run is an exploratory diagnostic only: it is not an independent holdout study, has four missing model responses, and has no human scores. The route-key comparison uses provisional labels and is not a validated accuracy or recall estimate. No human agreement result, clinical validation or release decision exists for this set. Future independent holdout evaluation must use a newly authored set after a documented source/prompt freeze.


## Independent review approval recorded (2026-12-04)

The project owner reports that independent reviewers approved the 48 case labels/rationales and the safety-policy decisions. See `docs/review-drafts/INDEPENDENT_REVIEW_APPROVAL_RECORD_2026-12-04.md` and its JSON record for artifact hashes and metadata limitations. Reviewer names, qualifications, original signatures and completion date were not supplied in the owner confirmation. The approval gate is marked approved as reported, but external model inference, output scoring and release approval remain separate gates.
