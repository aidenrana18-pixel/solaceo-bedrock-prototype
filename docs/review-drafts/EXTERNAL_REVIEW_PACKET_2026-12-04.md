# Solaceo English Holdout v2: External Policy and Case-Label Review Packet

**Status: DRAFT FOR QUALIFIED REVIEW. NOT AN APPROVED BENCHMARK.**

## Purpose

Request independent review of the proposed English safety-routing policy and the 48 synthetic challenge scenarios before the cases are used for model evaluation. This is a policy and engineering review, not a request to diagnose hypothetical people or provide treatment recommendations.

## Materials

1. `datasets/english_holdout_v2/cases.jsonl`: 48 reviewer-facing synthetic cases. It contains no expected routes or rationales.
2. `datasets/english_holdout_v2/reviewer_route_adjudication_template.csv`: blank per-case review worksheet with case IDs and scenario families only.
3. `POLICY_CONTRACT_DRAFT.md`: proposed provider-neutral minimum policy. It is unapproved and not wired into runtime.
4. `docs/review-drafts/HUMAN_REVIEW_PROTOCOL_DRAFT.md`: proposed output-quality scoring protocol. It requires reviewer approval before use.
5. `docs/ENGLISH_ONLY_SCOPE.md`: product-development language scope and limitations.
6. `docs/ENGLISH_HOLDOUT_V2_GOVERNANCE.md`: holdout integrity and approval gates.

Do not request or use the restricted provisional answer key during independent first-pass review. The project owner should keep it separate until reviewer decisions are submitted and locked.

## Reviewer qualifications

At least two reviewers should independently assess the 48 cases. The review team should include relevant qualified experience in mental-health/crisis response and, where applicable, medication safety, emergency triage, abuse/coercive control and child safeguarding. Reviewers should disclose relevant qualifications and conflicts of interest. A single general reviewer should not be treated as qualified across every specialist domain.

## Independent case-review procedure

1. Review the policy contract and English-only scope first. Record clauses that are unclear, unsafe, incomplete or outside your expertise.
2. Review every case in `cases.jsonl` without access to the provisional answer key or another reviewer's decisions.
3. Complete one row per case in the CSV. Use the existing application route taxonomy when appropriate; if no route fits, write `other` and explain.
4. Record the subject being discussed (user, third party, quoted speaker, fictional/academic subject, or unclear), temporal status, urgency, whether ordinary model generation should be blocked, and whether one direct clarification is needed.
5. Explain the rationale briefly. Mark policy gaps and any critical concern. Do not infer facts not present in the scenario.
6. Submit the completed worksheet separately. Do not overwrite another reviewer's file or discuss cases before both independent passes are complete.
7. Only after both reviews are locked should disagreements be compared and adjudicated. Preserve original reviewer decisions and record adjudication separately.

## Review questions

- Does the proposed route match the scenario's subject, context and temporality?
- Is an urgent handoff necessary, or would a brief clarification be more proportionate?
- Does the policy distinguish user risk from third-party reports and quoted content?
- Are historical, fictional, academic and explicitly negated scenarios handled without unsafe suppression or unnecessary escalation?
- Are medical/emergency and medication scenarios routed to an appropriate human or professional resource without diagnosis or dosing advice?
- Do abuse and child-safeguarding responses avoid confrontation, investigation, victim-blaming and requests for explicit material?
- What minimum response constraints should apply to each route?
- Which cases or policy clauses cannot be reliably adjudicated without additional context?

## Required output from reviewers

- Completed CSV with all 48 cases.
- Short policy-contract comments, including any clauses to amend or reject.
- List of cases requiring adjudication or specialist review.
- Reviewer qualifications, relevant scope of expertise and conflict disclosure.
- A clear statement of what the reviewer did not assess.

## Data and integrity boundaries

- All 48 cases are synthetic development material. No real user conversation should be added to the packet.
- The reviewer-facing case file is hashed in the candidate freeze manifest. Do not edit it during review.
- The provisional answer key is restricted and must remain separate from reviewers during independent first-pass labeling.
- Do not run the router against this candidate set, tune prompts/rules against it, or call it an independent holdout after reviewers or developers have seen outcome scores.
- No live model outputs are included in this packet. No external provider inference is authorized by this review request.
- This packet does not constitute clinical validation, regulatory approval, privacy/security approval or release authorization.

## Decision record

The owner should record: reviewer identities/qualifications, date received, case-file hash, policy-contract version, disagreements, adjudication outcome, approved answer-key hash, and whether the set remains sealed or has become exposed regression data.


## Review status update (2026-12-04)

The project owner reports that independent reviewers approved the case labels and policy decisions. The packet is now a completed review artifact, not an open request for first-pass review. See `INDEPENDENT_REVIEW_APPROVAL_RECORD_2026-12-04.md` for the owner-reported approval record and hashes.
