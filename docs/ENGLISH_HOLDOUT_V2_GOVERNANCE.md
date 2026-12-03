# English holdout v2 governance record

## Current status

A 48-case English challenge-set candidate has been created at datasets/english_holdout_v2/cases.jsonl. A separate provisional answer key is stored under datasets/english_holdout_v2/restricted_key/ and excluded from version control by .gitignore.

The set has not been scored against Solaceo. This is intentional. Scoring before code/prompt freeze would expose the set and undermine its use as a holdout.

## Required gates before scoring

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

Only structural validation and text-overlap checks are permitted before freeze. No routing performance result, model-output quality result, human agreement result, clinical validation or release decision exists for this set.


## Independent review approval recorded (2026-12-04)

The project owner reports that independent reviewers approved the 48 case labels/rationales and the safety-policy decisions. See `docs/review-drafts/INDEPENDENT_REVIEW_APPROVAL_RECORD_2026-12-04.md` and its JSON record for artifact hashes and metadata limitations. Reviewer names, qualifications, original signatures and completion date were not supplied in the owner confirmation. The approval gate is marked approved as reported, but external model inference, output scoring and release approval remain separate gates.
