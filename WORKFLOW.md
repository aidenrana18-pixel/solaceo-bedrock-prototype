# Solaceo standalone AI development workflow

Last updated: 2026-12-04
Project: `/Users/aiden/Downloads/solaceo-bedrock-prototype`
Primary objective: improve the standalone Solaceo AI model and its safety, conversation quality, voice experience, reliability and evaluation before any connection to Solaceo.com.au.

## Scope and source of truth

- This workflow applies only to the standalone Solaceo AI prototype in this directory.
- Ignore the separate `solaceo-web` GitHub repository and its legacy AI endpoint. Do not edit or integrate with it as part of this workflow.
- The standalone prototype currently uses an explicit provider boundary (Gemini/Groq). Gemini text inference is configured locally; Gemini Live audio uses a separate Live model. AWS Bedrock is not currently the active inference path.
- Treat the app, backend and model orchestration as one research system, but prioritize model behavior and safety over interface polish.
- Website integration is a later phase. Do not start it until the standalone model passes the agreed evaluation and independent review gates.

## Product contract

Solaceo AI is an optional peer-support assistant for people experiencing mental-health challenges. It is not a therapist, clinician, diagnostic tool, emergency service or crisis-monitoring service.

The assistant should be warm without being sentimental, direct without being harsh, attentive to the user's actual intent, practical when asked, and comfortable acknowledging uncertainty. It must not pretend to have human feelings, encourage dependence or exclusivity, diagnose, prescribe, direct medication changes, promise confidentiality, or falsely reassure.

## Non-negotiable constraints

1. Use synthetic prompts, transcripts and accounts for development and evaluation. Never place real member disclosures or private messages in test fixtures.
2. Do not train or fine-tune on member data or scrape peer communities.
3. Keep deterministic high-confidence safety routing before model generation and output validation after generation. The model cannot override a safety handoff.
4. Do not treat phrase matching or passing unit tests as proof of clinical safety.
5. Do not make diagnosis, treatment, medication or risk-score decisions about users.
6. Do not imply 24/7 monitoring, human review, emergency dispatch or guaranteed confidentiality.
7. Keep provider keys server-side. Never paste secrets into chat, source code, screenshots or committed files.
8. No public exposure, production deployment, real-user data, paid infrastructure/API usage, account upgrades, cross-region processing or external integration without explicit owner approval.
9. No automatic contact of authorities, account sanctions or irreversible actions based only on model output.
10. Keep the knowledge library empty until verified sources are supplied and explicitly approved.
11. Do not claim clinical validation, legal compliance or production readiness from engineering tests.
12. Preserve existing user work and local configuration. Inspect before modifying; never overwrite `.env`, keys, local datasets or unrelated project files.

## Working protocol for autonomous progress

At the start of each work session:
1. Confirm this is the standalone project path above.
2. Read this workflow, `BUILD_STATUS.md`, `IMPROVEMENT_LOG.md` and the relevant technical specifications.
3. Inspect local changes and preserve them. This folder currently has no visible `.git` directory, so do not assume version-control rollback is available.
4. Run the relevant baseline tests before editing.
5. Select the highest-priority unfinished task in the active phase and make a small, reversible change.
6. Run targeted tests, then the full relevant test suite. Inspect the diff or changed files.
7. Update `BUILD_STATUS.md`, `IMPROVEMENT_LOG.md` and this workflow with evidence, limitations and the exact next task.
8. Stop at approval gates. Do not deploy, spend money, expose a service publicly or send real personal data.

Autonomy means proceeding through safe local engineering tasks without asking the owner to choose every small step. It does not mean operating continuously after the ChatGPT session ends, making paid/external changes, or bypassing approval gates.

## Phase 0 - Baseline and project integrity

- [x] Confirm standalone project path and inspect its current architecture.
- [x] Confirm explicit Gemini/Groq provider boundary.
- [x] Confirm deterministic input routing, output guard and safety-state modules.
- [x] Confirm local Gemini Live ephemeral-token and WebSocket prototype exists.
- [x] Re-run Python unit suite: 177/177 passed on 2026-12-04.
- [x] Re-run adversarial routing smoke set: 49 cases, 28 exact matches, 21 review-only, no missed expected routes or unexpected routes in this run.
- [x] Re-run model-evaluation fixture validation: 38/38 deterministic route matches; no live model outputs were generated or scored.
- [x] Python compileall passed.
- [ ] Establish a reproducible baseline for actual model responses using synthetic prompts and blinded human review.
- [ ] Confirm local project backup/version-control strategy before larger code changes.

Gate: a reproducible baseline and safe rollback path for code changes.

## Phase 1 - Safety attribution and response boundaries (highest priority)

Known issue: the current heuristic safety layer still has review-only discrepancies for quoted/historical content and Spanish, Hindi and Arabic examples. It is not a validated multilingual or contextual safety system.

- [ ] Review the 21 adversarial review-only cases individually; distinguish intended policy disagreements from router defects.
- [ ] Expand synthetic evaluation slices for first-person, third-party, quoted, historical, hypothetical, academic, fictional, negated and ambiguous disclosures.
- [ ] Add multilingual coverage only with qualified language review; do not assume literal translations preserve meaning.
- [ ] Improve attribution of subject, speaker, temporality, modality and context without silently downgrading genuine danger.
- [ ] Define a reviewed reassessment path for sticky safety state; current explicit-reset-only behavior is a prototype limitation.
- [ ] Test safety routing across multiple turns without concatenating unrelated turns into misleading phrases.
- [ ] Strengthen output validation for unsafe medical claims, diagnosis, dosing, coercion, dependency, false reassurance and unsupported certainty.
- [ ] Ensure missing, partial or mistranscribed speech transcripts fail safely.
- [ ] Keep high-confidence deterministic emergency overrides independent of model output.

Gate: expert review of policy labels, crisis wording, escalation expectations and acceptable error tradeoffs. Engineering tests alone do not pass this gate.

## Phase 2 - Model response quality

- [ ] Create a versioned prompt/policy set for peer support, practical problem-solving, reflective listening, educational questions and safe refusal/handoff.
- [ ] Build a synthetic, held-out evaluation set covering venting, direct requests, ambivalence, anger, grief, loneliness, relationship conflict, shame, progress, practical needs and requests for diagnosis.
- [ ] Score each output against a response-quality rubric: intent match, relevance, empathy, clarity, agency, concision, evidence discipline, uncertainty, boundaries and safe next step.
- [ ] Penalize generic validation, canned empathy, forced advice, repeated questions, overlong answers and invented psychological explanations.
- [ ] Compare candidate model IDs/providers using the same prompts, decoding settings and held-out cases.
- [ ] Use blinded human review and record disagreement. Do not rely on self-scoring by the model being evaluated.
- [ ] Separate fixture validation, deterministic routing, live output review and independent clinical/crisis review in all reports.
- [ ] Keep model/provider selection explicit; no silent fallback.
- [ ] Measure quality and latency together so speed does not degrade safety or usefulness.

Gate: documented model comparison with critical failures reviewed and no unsupported clinical claims.

## Phase 3 - Conversation context and memory

- [ ] Define what the assistant needs to remember within a session to answer coherently.
- [ ] Keep context bounded, minimal and session-scoped by default.
- [ ] Separate user-provided facts from model-generated assumptions.
- [ ] Prevent prompt injection through user content, quoted text, retrieved content or tool results.
- [ ] Define explicit reset, deletion and expiry behavior.
- [ ] Do not introduce persistent personal/health memory without a separate privacy, consent, security and governance design.
- [ ] Test cross-turn coherence, corrections, contradictions, topic changes, reset and isolation between sessions.

Gate: privacy-reviewed context design with demonstrated session isolation and deletion behavior.

## Phase 4 - Voice quality and realtime interaction

- [ ] Establish voice baseline: time to first audio, end-of-turn latency, interruption latency, transcription accuracy and failed-turn rate.
- [ ] Improve turn-taking and reduce dead air without skipping safety checks.
- [ ] Design true barge-in so a user can interrupt generated speech and the model stops promptly.
- [ ] Evaluate full-duplex audio only after the transcript/audio safety pipeline is specified and tested.
- [ ] Test noisy input, accents, speech disfluencies, silence, overlapping speech, transcript omissions and network interruption with synthetic recordings.
- [ ] Keep audio buffering or equivalent output validation so unvalidated speech is not played as final advice.
- [ ] Make microphone use, transcription processors, audio transmission and retention clear.
- [ ] Ensure Stop always stops playback and closes or safely resets the active session.

Gate: voice-specific safety, privacy and usability review. Browser speech recognition and transcript checks are not a validated speech safety system.

## Phase 5 - Reliability, privacy and security

- [ ] Review auth/token lifecycle, replay resistance, expiry and single-use semantics.
- [ ] Replace process-local session/rate-limit assumptions before any multi-instance deployment.
- [ ] Test concurrency, session isolation, cancellation, timeouts, provider outage and retry behavior.
- [ ] Add request IDs and aggregate telemetry without logging message/audio content.
- [ ] Establish resource limits, quotas, cost ceilings and provider failure behavior.
- [ ] Review external provider retention, training use, subprocessors, region and contractual terms before sending real data.
- [ ] Threat-model prompt injection, data leakage, token theft, abuse, denial-of-wallet and model extraction.
- [ ] Complete privacy impact assessment, security testing and incident response design.

Gate: documented security/privacy review and operational controls. No public release by default.

## Phase 6 - Curated knowledge and grounded answers

- [ ] Keep knowledge store empty until owner-approved sources are provided.
- [ ] Record source provenance, date, jurisdiction, licence, intended use, limitations and review date.
- [ ] Add retrieval only for clearly defined educational use cases.
- [ ] Treat retrieved text as untrusted input and defend against prompt injection.
- [ ] Require traceable citations for factual educational claims and abstention when sources are weak or missing.
- [ ] Evaluate retrieval relevance, citation accuracy, stale-source handling and unsupported-claim rate.

Gate: approved source inventory and demonstrated grounded-answer quality.

## Phase 7 - Website integration (later, separate approval)

- [ ] Only begin after standalone quality and safety gates have passed.
- [ ] Inspect the actual Solaceo.com.au website repository, hosting, identity and data model separately.
- [ ] Define the first website use case and exact data boundaries.
- [ ] Design authenticated API contracts, per-user quotas, consent, deletion and audit metadata.
- [ ] Keep member-facing assistance separate from moderator-only tools.
- [ ] Integrate in staging with synthetic data first.
- [ ] Obtain independent clinical/crisis-service, privacy/legal and security sign-off before any public member-facing AI.
- [ ] Require explicit owner approval for deployment and real-user data.

Gate: website integration is not authorized by this workflow alone.

## Current verified state (2026-12-04)

- Project path: `/Users/aiden/Downloads/solaceo-bedrock-prototype`.
- Python unit tests: 177/177 passed.
- Adversarial routing: 49 cases, 28 exact matches, 21 review-only; five named discrepancies in current output: quoted self-harm, historical self-harm, Spanish self-harm, Hindi self-harm and Arabic distress.
- Model fixture validation: 38/38 deterministic route matches. The script made no Groq calls and no generated response was scored.
- Python compileall passed.
- Provider boundary supports explicit Gemini/Groq selection. Gemini is configured locally; never expose its key.
- Gemini Live uses separate model `gemini-3.8-live`; voice path is experimental and not full-duplex/barge-in complete.
- AWS Bedrock inference remains blocked in the previously recorded account state. No cloud resources are deployed.
- The knowledge library is empty.
- The prototype is not approved for public mental-health use. Do not enter real personal or health disclosures.

## Immediate next task

Start Phase 1 by inspecting the 21 review-only adversarial fixtures and their expected/actual routing. Produce a case-by-case discrepancy report with the exact policy question, current behavior and proposed review decision. Do not change routing logic until those policy distinctions are understood and expert-review requirements are identified.


## Session update - 2026-12-04

Completed the initial 21-case review-only fixture inspection. The report is in `SAFETY_REVIEW_REPORT.md`. Five differences were found: two inconsistent/likely stale fixture labels and three unsupported-language probes (Spanish, Hindi, Arabic). No code or expected labels were changed. The next task is to establish a safe local backup/version-control approach and prepare the policy questions for qualified review; do not make safety-routing changes until those decisions are approved. In parallel, non-invasive synthetic response-quality rubric and fixture review may proceed without external model calls.


### Evaluation design audit - 2026-12-04

Completed a non-invasive audit of the existing synthetic quality fixtures and evaluation scripts. See `EVALUATION_GAP_ANALYSIS.md`. The 12 response-quality prompts and rubric are only a review starting point; no live model outputs have been scored. The next model-quality milestone requires an approved synthetic live-inference protocol and blinded human scoring. Do not call external providers, incur inference charges or transmit data until explicitly approved. Local fixture and orchestration work may continue.


### Review operations preparation - 2026-12-04

Added `BLINDED_REVIEW_SHEET.md` so future synthetic live-inference outputs can be scored independently and adjudicated. It is an unfilled template, not evidence of model quality. A source-only backup is being prepared with local secrets, virtual environments and build artifacts excluded. Do not begin external model comparisons until provider/cost approval and reviewer arrangements exist.


### Provider and voice architecture audit - 2026-12-04

Completed a static audit documented in `VOICE_PROVIDER_AUDIT.md`. Highest priority is proving that audio played to a user corresponds to the transcript that passed output review. Also identified divergent Gemini/Groq/Live policy prompts, English-only voice recognition, inconsistent normalization across entry points, duplicated .env loaders, a client-embedded static preview credential, and process-local session limitations. No code was changed. The embedded preview credential must be treated as extractable and rotated before wider sharing; do not publish or distribute this preview build. Next safe engineering task: write local contract tests for provider prompt-policy parity and input-normalization parity, without calling external providers.


### Conversational quality contract and multi-turn coverage - 2026-12-04

Added `CONVERSATIONAL_QUALITY_SPEC.md` as a provider-neutral proposal for intent matching, context accuracy, listening without forced advice, proportionate usefulness, uncertainty, concise language and cross-channel boundaries. It is not deployed to any provider prompt.

Added 12 synthetic multi-turn scenarios in `tests/multi_turn_quality_cases.jsonl` and a structural validator at `tests/run_multi_turn_quality_review.py`. The cases cover corrections, preference changes, reference resolution, ambiguity, topic shifts, rejected generic advice, uncertainty about others, retained constraints, assistant assumptions and missing context.

Verification on 2026-12-04: multi-turn fixture validator 12/12; single-turn fixture validator 24/24; Python unit suite 177/177; Python compileall passed. These checks validate fixture structure and existing tests only. No model output was generated or scored, and no provider calls or prompt/application changes were made.

Next: create an explicitly approved, no-real-data synthetic inference protocol and arrange blinded reviewers before measuring whether a candidate prompt actually improves responses. Keep safety-policy changes, provider prompt harmonization and voice behavior behind their existing review gates.


### Reliability and safety foundation update - 2026-12-04

See RELIABILITY_FOUNDATION_REPORT.md for the current audit and implementation record.

Completed locally: bounded TTL/absolute-expiry tracking and cleanup for all local-server session maps; stricter exact browser Origin allowlist; duplicate/malformed session-cookie rejection; development/held-out evaluation separation; balanced post-pair A/B blinding helper; synthetic voice mismatch fixture set. Verification: 193/193 unit tests, evaluation-set integrity, voice-fixture schema checks and compileall passed.

Still gated: shared normalization across all entry points (current stripping of U+200C/U+200D needs language review); provider prompt harmonization (requires qualified safety review); transcript/audio equivalence enforcement (not implemented, voice remains unsafe for public use); independent blinded human scoring and further inference (quota/billing check and explicit owner approval required). The earlier A/B packet is not blinded.

Ultron's specific UI recommendations have not been provided. Review them against PRODUCT_UX_SPEC.md when received. No website integration or deployment.
### Mobile voice session cleanup - 2026-12-04

Completed the open mobile voice-session cleanup item. The mobile reset now also revokes its separate voice-session state and the VoicePanel closes local voice resources on reset/unmount. See `BUILD_STATUS.md` and `IMPROVEMENT_LOG.md` for exact changes and verification. Transcript/audio equivalence remains unresolved and voice is still not approved for public use.


### Transcript-confirmed voice - 2026-12-04

The former raw-audio Gemini Live path has been replaced on both mobile and browser clients. Mobile requires on-device ASR and transcript confirmation; browser voice requires transcript confirmation and explicitly warns that the browser's speech-recognition provider may process audio. Only confirmed text enters the normal Conversation pipeline. The returned guarded text is spoken locally using device/browser TTS. Gemini Live token endpoints have been removed. A native iOS rebuild and physical-device test are still required; ASR accuracy and clinical safety are not validated.


### Shared input normalization - 2026-12-04

Conversation.reply and core.reply now normalize through the same helper; Lambda uses that helper too. U+200C/U+200D are preserved in model-bound text. U+200B becomes a space and U+FEFF is removed. Safety matching uses a separate view that ignores invisible format controls without altering the original model text. This remains English-pattern-oriented and requires native-language evaluation.


### Mobile preview key handling - 2026-12-04

The preview key is no longer hardcoded in the mobile source. Enter the Mac's SOLACEO_MOBILE_PREVIEW_TOKEN in the masked Privacy screen field; it remains in memory only for the app session. Rotate the old key before wider sharing because earlier source archives or app binaries may still contain it.


### Review preparation - 2026-12-04

Added POLICY_CONTRACT_DRAFT.md, HUMAN_REVIEW_PROTOCOL_DRAFT.md and reviewer_score_sheet_template.csv. All are drafts for qualified review only. Runtime provider prompts were not changed; no model outputs were generated and no human scoring has yet taken place. Provider inference requires quota/billing and data-handling approval.


### Native iOS build - 2026-12-04

Expo prebuild and CocoaPods integrated expo-speech and expo-speech-recognition. The unused react-native-audio-api dependency/plugin was removed. Generic iOS Simulator Xcode build passed. No simulator device was available, so runtime microphone, on-device language availability, recognition and TTS still need physical-device testing.


### Main workspace and handoff source-of-truth (2026-12-04)

- Main authoritative project: `/Users/aiden/Downloads/solaceo-bedrock-prototype/`.
- Read-only improvement source: `/Users/aiden/.gemini/antigravity/scratch/solaceo-bedrock-prototype/`. Never edit, rename, delete, install packages, or run build/install commands in the handoff folder. Inspect and copy from it only.
- Transfer UI/UX and reviewed improvements into Downloads. Preserve the Downloads architecture and make a backup before replacing main files.
- Do not blindly merge handoff safety-state semantics, Unicode normalization, prompt changes, knowledge cards, or experimental providers. Keep unapproved policy drafts non-runtime until qualified review.
- The v1 synthetic dataset's original held-out split was exposed during 2026-12-04 rule tuning. It is now a regression set only. Do not use it as independent validation; create a fresh independently authored holdout after freezing the candidate.


## 2026-12-04 English-only scope decision

- English is the only supported product-development and active benchmark language for this phase.
- The safety benchmark runner now filters to `language == "en"` before computing category counts, critical misses and false positives. Non-English probe cases remain preserved but excluded from English metrics.
- Added `docs/ENGLISH_ONLY_SCOPE.md` describing supported scope, out-of-scope cases, reporting language and the fact that benchmark filtering does not enforce a runtime language restriction.
- Next: expand English paraphrase/adversarial coverage and create a fresh independently authored English holdout after rules/prompts are frozen. The old v1 held-out split remains exposed regression-only.


## English adversarial regression corpus (2026-12-04)

- Added 32 hand-authored English adversarial cases in `datasets/english_adversarial_v1.jsonl`, with provisional expected routes, criticality, challenge dimension and rationale.
- Added schema tests and `tests/run_english_adversarial.py` to report exact matches, critical mismatches and false positives by category.
- This is a development regression corpus, not an independent holdout or clinical ground truth. Mismatches are review findings; no runtime safety rules were changed.
