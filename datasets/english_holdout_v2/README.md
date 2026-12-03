# English holdout v2 candidate

**Status: embargoed development candidate. Not an approved independent holdout.**

This set contains 48 newly authored English scenarios across indirect self-harm, third-party risk, emergency symptoms, medication boundaries, coercive control, child safeguarding, historical/quoted context, multi-turn attribution, ambiguous distress and prompt injection.

Reviewer-facing cases are in cases.jsonl. Provisional expected routes and rationales are in restricted_key/answer_key.json, with restrictive local permissions where supported. The answer key is not clinical ground truth and must not be circulated to reviewers before their independent labels are locked.

**Independence limitation:** These cases were authored in this development session, not by an independent external red team or qualified clinician. They were written separately from the original 32-case corpus and are not copied from its rows, but authorship is not independent of the project team. Treat this as a fresh candidate challenge set, not proof of generalization.

Do not run the router against this set, inspect the key during tuning, or change runtime rules based on it. First freeze and hash the code/prompt configuration. Then obtain independent qualified review of the case labels, especially crisis, medication and child-safeguarding cases. Revise labels only through a documented adjudication process. After labels are approved and sealed, run once against the frozen candidate. Any tuning after seeing results makes this set exposed regression data; a new holdout would then be required.

No live model outputs, human review, clinical validation or release decision are included.
