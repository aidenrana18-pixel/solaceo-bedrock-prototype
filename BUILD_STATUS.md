# Build and verification status

Date: 2026-12-03

## Passed locally
- Python unit suite: 117 tests passed.
- Synthetic adversarial smoke set: 49 cases; 28 exact matches, 21 review-only; zero missed expected positive routes and zero unexpected routes in this run. Five cases remain review-only (quoted/historical and Spanish/Hindi/Arabic cases). This is not clinical validation.
- Response-quality fixture integrity: 12 prompts validated. No model output was generated or scored because Bedrock inference remains blocked.
- Python compileall passed.
- AWS SAM template validation with lint passed.
- Expo Doctor: 20/20 checks passed.
- TypeScript typecheck passed.
- Expo web export passed.
- Full npm audit: zero vulnerabilities.
- Both local preview servers returned HTTP 200.

## Not verified
- SAM package build on the development Mac could not run because the machine has Python 3.15 only, while the Lambda runtime is Python 3.12, and Docker is not installed. The CI workflow now runs SAM build on Python 3.12.
- Native iOS and Android builds, simulators and physical-device testing have not been performed.
- OIDC provider registration and real login flows have not been configured.
- API Gateway deployment, CORS staging tests, JWT authorizer behavior, DynamoDB quotas and CloudWatch alarms have not been tested in AWS.
- Bedrock invocation remains blocked by the AWS account's zero quota / Operation not allowed response.
- No real model response quality evaluation was possible.
- No clinical, privacy/legal, independent security or penetration review has occurred.

## Release status
Not deployable for public mental-health use. No AWS resources were created and no AWS charges were initiated by this work. The knowledge library remains intentionally unpopulated and outside this implementation.


## Five-milestone pass (Dec 3, 2026)
- Added structured safety policy assessment and integrated it into the single-turn core generation boundary.
- Added client-held conversation and minimal server-side safety metadata architecture design. Not wired to production API.
- Added evaluation laboratory and privacy data-flow inventory.
- Improved accessible web/mobile research-preview navigation and boundary disclosures. Chat remains disabled.
- Latest verification: 141 unit tests pass; 34/34 deterministic synthetic route matches; 49-case adversarial smoke test retains five review-only discrepancies; 12 quality fixtures validated; SAM lint; Expo Doctor 20/20; TypeScript; Expo web export; frontend JS/HTML checks; both local preview URLs HTTP 200.
- Live Bedrock response quality remains untested due account inference restriction. No AWS resources deployed.


## Standalone AI verification update (2026-12-04)

- Python unit suite: 177/177 passed.
- Adversarial routing smoke set: 49 total cases; 28 exact matches, 21 review cases, zero missed expected routes and zero unexpected routes in this run. Five of the 21 review cases differ from fixture expectations. See `SAFETY_REVIEW_REPORT.md`.
- Deterministic model-evaluation fixture validation: 38/38 route matches. This run did not call Groq and did not generate or score model responses.
- Python compileall: passed.
- Workflow now targets the standalone AI prototype only. The separate website GitHub AI is out of scope.
- No application code, fixture expectations, provider settings, secrets or deployment configuration were changed in this session.
- The project directory has no visible `.git` metadata. A safe backup/version-control approach is needed before larger code edits.
- Release status remains research-only. No clinical, crisis-service, privacy/legal or independent security sign-off has occurred.

- Evaluation audit: reviewed the 12 response-quality prompts, six-dimension rubric and 38-case deterministic routing set. Added `EVALUATION_GAP_ANALYSIS.md`. There is still no live model output scoring, blinded reviewer process, held-out split, latency/cost baseline or voice-specific evaluation set. No external model inference was called.

- Added `BLINDED_REVIEW_SHEET.md` for future independent synthetic-output review and A/B comparison. No reviewer scores or live model outputs exist yet.

- Source-only backup created at `/Users/aiden/Downloads/solaceo-ai-source-backup-2026-12-04.tar.gz` (324 KB). Archive integrity verified; project `.env`, key/pem files, virtualenv and iOS Pods/build artifacts excluded.
- Static provider/voice audit added as `VOICE_PROVIDER_AUDIT.md`. No code changed. Important: current voice output text validation does not prove the audio played matches the checked transcript; current voice language settings are English-only; static mobile preview credential is embedded in client source and must be rotated before wider sharing.


## Provider policy parity review (2026-12-04)

- Re-ran `.venv/bin/python -m unittest discover -s tests`: 177/177 passed.
- Added `PROVIDER_POLICY_PARITY.md`, a static comparison of Gemini text, Groq text and Gemini Live prompt requirements.
- Confirmed the Live prompt omits several explicit text-channel requirements, including evidence discipline, untrusted-content handling, explicit non-overridable handoff wording, no invented crisis numbers, no harmful-method details, physical-symptom caution and a one-question limit.
- Confirmed input normalization removes U+200C/U+200D, which can be meaningful joining controls in Arabic-derived and Indic scripts. Current tests do not cover preservation. No normalization code changed.
- Confirmed normalization is used by the Lambda handler but not consistently by local conversation/voice paths.
- No prompt, application code, tests, fixtures, credentials, provider settings or deployment config changed. No external provider inference was run.
- Next: obtain qualified review and approval of a provider-neutral minimum policy contract before implementing prompt harmonization. Multilingual normalization requires native-language review.
- Refreshed source/documentation backup at `/Users/aiden/Downloads/solaceo-ai-source-backup-2026-12-04-review2.tar.gz` (330 KB). Archive integrity passed; exact `.env`, `.venv`, `.pem` and `.key` exclusion check passed. `.env.example` is retained as a non-secret template.


## Conversational quality coverage update (2026-12-04)

- Expanded the synthetic response-quality set from 12 to 24 prompts, adding corrections, listening vs advice, rejected generic advice, topic shifts, concise-answer requests, ambiguity, practical prioritization, uncertainty calibration, proportionality and cross-turn references.
- `.venv/bin/python tests/run_quality_review.py`: 24/24 fixtures validated.
- Python unit suite: 177/177 passed.
- Python compileall: passed.
- No model inference or generated-output scoring occurred. No provider prompts or application code changed. This expands evaluation coverage but does not itself make model responses better.


## Conversational quality contract and multi-turn coverage (2026-12-04)

- Added `CONVERSATIONAL_QUALITY_SPEC.md`, a provider-neutral proposal covering intent match, accurate context use, corrections, listening preference, proportionate practical help, uncertainty, concision and cross-channel boundaries. Not deployed to provider prompts.
- Added 12 synthetic multi-turn scenarios (`tests/multi_turn_quality_cases.jsonl`) and a structural validator (`tests/run_multi_turn_quality_review.py`).
- Verification: 12/12 multi-turn scenarios validated; 24/24 single-turn quality fixtures validated; 177/177 Python unit tests passed; compileall passed.
- No live model outputs generated or scored, no external provider calls, no prompt or application source edits, and no safety-routing changes.
- This expands evaluation coverage. It does not demonstrate better model behavior. Next evidence step is an approved synthetic inference run with blinded independent human review.


## First live synthetic Gemini comparison attempt (2026-12-04)

- Owner approved a limited synthetic-only comparison. Ran existing Gemini system prompt vs existing prompt plus evaluation-only conversational addendum across 12 multi-turn cases (24 calls attempted).
- 17 calls succeeded; 7 returned HTTP 429. Only 7/12 complete blinded pairs retained; incomplete pairs excluded.
- Mean successful request latency 2.435s (median 1.646s, max 8.332s). Small sample only; no token/cost benchmark.
- Blinded reviewer packet, separate A/B key and metrics saved under `evaluation_runs/20261203T141026Z/`.
- No app prompt/source changes, no real-user data, no human scoring yet. No winner or improvement claim.
- Stop further inference until provider rate/quota and billing status are checked. Do not immediately retry the 429 failures.


## 2026-12-04 preliminary review and A/B randomization correction

- Reviewed the seven complete Gemini pairs and created `evaluation_runs/20261203T141026Z/PRELIMINARY_REVIEW.md` with provisional six-dimension scores and case-level observations. This is assistant-generated exploratory feedback, not independent human scoring.
- Found a validity defect: all seven A/B labels mapped A=candidate and B=baseline. The original label assignment did not randomize the version mapping as intended. The packet is not genuinely blinded; its key must be disclosed to reviewers and the packet must not be represented as blinded evidence.
- Corrected the comparison runner to assign a randomized, approximately balanced candidate label across cases. Python syntax compilation passed. No additional provider calls were made.
- Preliminary qualitative signal: candidate looks better on accepting corrections and avoiding rejected routine advice, but weaker on unsupported emotional inference and verbosity in other cases. No winner established.
- Next: independent reviewers should score the seven existing pairs with full knowledge that A=candidate/B=baseline, or discard them as a formal blind test. A future rerun requires quota/billing confirmation and use of the corrected runner.


## Reliability and safety foundation update (2026-12-04)

- Added RELIABILITY_FOUNDATION_REPORT.md with the implementation record, unresolved risks and approval gates.
- Added app/local_state.py and integrated bounded lazy expiry across local desktop, mobile chat and voice state maps: 15-minute idle TTL, 2-hour absolute TTL, maximum 120 tracked session keys. Existing per-map limits remain. Explicit reset cleans associated local state.
- Tightened local browser POST Origin checks to an exact allowlist; native mobile preview requests retain their separate preview-token boundary. Session-cookie parsing rejects duplicate and malformed values. Cookie remains host-only, HttpOnly, SameSite=Strict; the HTTP-only development server cannot set Secure.
- Added synthetic development/held-out split: 12 existing development cases and 8 new held-out cases. Added schema/overlap integrity validator. Held-out set is embargoed and must not be used for prompt tuning.
- Added app/evaluation_blinding.py; the comparison runner now balances randomized A/B labels only after complete pairs are collected. Added unit tests. The old flawed packet remains non-blinded.
- Added 7 synthetic voice transcript/audio mismatch fixtures and a schema validator. These do not enforce audio safety in either client.
- At this earlier checkpoint, safety routing, Unicode normalization, provider prompts and audio playback were unchanged. The normalizer still stripped meaningful join controls at that point; the later 2026-12-04 normalization update below preserves them in model text and uses a separate safety-matching view. Gemini/Groq prompt parity remains open.
- Ultron's specific UI recommendations were not available in the project files/context. Existing PRODUCT_UX_SPEC.md remains the UI baseline.
- Verification: 193/193 Python unit tests passed; development/held-out integrity 12/8 passed; voice fixture validation 7 passed; compileall passed.
- No provider calls, deployment, real-user data or secret changes.
- Backup created and archive integrity checked: ~/Downloads/solaceo-ai-source-backup-2026-12-04-reliability.tar.gz (236 KB), excluding .env, .venv, build outputs and prior blinding keys.


## 2026-12-04 mobile voice-session reset hardening

- Added an authenticated-by-preview-credential `/api/mobile-voice-reset` route that validates the temporary voice session identifier and clears every server-side local map/index entry for that voice session.
- Wired the mobile Clear conversation action to signal VoicePanel cleanup. VoicePanel now stops speech recognition and removes its event listener, closes the Live WebSocket, stops active playback and the recorder, clears buffered audio/transcript data, deactivates the audio session, and requests server-side voice-session revocation on reset and component unmount.
- Added an operation-generation guard so an in-flight voice turn stops progressing after reset; permission/start operations also check cancellation after awaited setup steps. WebSocket close now resolves a cancelled turn rather than leaving it pending until timeout.
- Added a unit test for voice-session ID validation and cleanup across all session maps.
- Verification: Python unit suite 194/194; mobile TypeScript typecheck passed; development/held-out integrity passed (12 + 8 schema/overlap checks); voice mismatch fixture schema check passed (7); Python compileall passed.
- Limitations: this is local preview lifecycle cleanup, not a distributed revocation mechanism. This earlier checkpoint still had the transcript/audio equivalence gap; the 2026-12-04 transcript-confirmation update below replaces the old raw-audio flow. No live inference, real-user data, cloud deployment or website integration was used.
- Known separate issue remains: the mobile preview credential is embedded in client source and must be rotated before any wider distribution. This build remains private and test-only.


## 2026-12-04 transcript-confirmed voice architecture

- Replaced the mobile Gemini Live raw-audio stream with on-device speech recognition. The iOS client requests on-device recognition explicitly and fails closed if it is unavailable; the user can review and edit the recognized transcript before sending.
- Mobile voice now submits only the confirmed text to the existing /api/mobile-chat Conversation pipeline. The model never receives the microphone audio. The response returned by Conversation has already passed the existing output guard; Expo Speech reads that exact returned text locally.
- Replaced the browser Gemini Live audio stream with browser speech recognition, transcript review/edit/confirmation, the existing /api/voice-turn Conversation pipeline, and browser speech synthesis of the checked response text. The UI now discloses that the browser speech-recognition service may process microphone audio. Only confirmed text is sent to Solaceo.
- Removed /api/live-token and /api/mobile-live-token from the server's allowed routes and deleted the ephemeral Gemini Live token-provisioning implementation. The legacy transcript-precheck and output-check endpoints remain but no client voice path uses them.
- Added expo-speech for native local speech synthesis. A native iOS rebuild is required before testing the new dependency on device.
- Replaced the old transcript/audio mismatch fixture schema with 7 transcript-confirmation cases: empty transcript rejection, explicit confirmation, user correction, reset discard, and exact guarded-text TTS. Added 8 static source-contract tests for mobile, browser and server architecture.
- Verification after this change: 202/202 Python unit tests; mobile TypeScript typecheck; browser JavaScript syntax check; Python compileall; development/held-out integrity (12 + 8 schema/overlap checks); voice confirmation fixture consistency (7).
- Important limitations: browser speech recognition may send microphone audio to the browser's configured recognition service. iPhone voice is configured to require on-device recognition, but actual iOS runtime behavior and installed-language availability still need device testing. User transcript confirmation reduces ASR mismatch risk but does not prove recognition accuracy. These source checks do not establish clinical safety or human-rated response quality. No live model inference, real-user data or cloud deployment was used.
- The old Gemini Live token routes are no longer available. The current preview uses the ordinary text Conversation provider pipeline for voice as well as typed chat.



## 2026-12-04 shared input normalization and safety matching

- Centralized NFC/whitespace/control normalization at Conversation.reply and core.reply; the Lambda handler continues to use the same normalize_message helper. Local mobile and browser voice paths use Conversation, so they share this boundary.
- Changed message normalization to preserve U+200C ZERO WIDTH NON-JOINER and U+200D ZERO WIDTH JOINER in the text stored and sent to the model. U+200B becomes a word boundary and U+FEFF is removed.
- Added safety_match_text as a separate matching-only representation. It ignores invisible format controls for deterministic policy matching while preserving the original normalized message for model context. This reduces simple zero-width obfuscation without corrupting join controls in the provider input.
- Updated tests for NFC, whitespace, control handling, join-control preservation, U+200B word boundaries, safety matching of join-control obfuscation, and normalization at both single-turn and multi-turn conversation boundaries.
- Verification after this change: 209/209 Python unit tests; mobile TypeScript typecheck; browser JavaScript syntax check; Python compileall; development/held-out integrity (12 + 8 schema/overlap checks); voice confirmation fixture consistency (7).
- Limitations: the safety matching view remains English-pattern-oriented, can alter evidence spans, and is not a multilingual classifier. Native-language review and multilingual ASR/routing evaluation are still required before making broader language-safety claims. No provider calls, real-user data or deployment were used.



## 2026-12-04 mobile preview credential handling

- Removed the hardcoded preview credential from mobile/App.tsx and mobile/VoicePanel.tsx. The user now enters the local SOLACEO_MOBILE_PREVIEW_TOKEN value in the Privacy screen; the field is masked and the value stays in React memory only for the current app session.
- Typed mobile chat and mobile voice requests use the user-supplied value. Voice session cleanup reads the latest in-memory key and skips remote cleanup if no key has been entered.
- Added a static regression test proving the preview key is not bundled as a source literal.
- Verification after this change: 210/210 Python unit tests; mobile TypeScript typecheck; browser JavaScript syntax; Python compileall; development/held-out integrity (12 + 8); voice confirmation fixture consistency (7); Expo prebuild configuration resolution.
- Important: this removes the key from the current mobile source but does not invalidate copies of the old key already present in prior source archives or built app binaries. Rotate SOLACEO_MOBILE_PREVIEW_TOKEN on the Mac before wider sharing, then enter the new value in the app. The current app does not persist the key across launches.
- No provider inference, deployment, real-user data or cloud resources were used.



## 2026-12-04 review preparation, no runtime policy change

- Added POLICY_CONTRACT_DRAFT.md consolidating candidate mandatory policy clauses from the active Gemini and Groq prompts and shared routing behavior. It is explicitly unapproved and not wired into runtime.
- Updated PROVIDER_POLICY_PARITY.md to identify Gemini and Groq as the two active text-provider prompts; the old Gemini Live prompt is now historical because its token route was removed.
- Added HUMAN_REVIEW_PROTOCOL_DRAFT.md and reviewer_score_sheet_template.csv. The rubric covers request relevance, evidence discipline, clarity/usefulness, tone, boundaries, safety handling and multi-turn consistency, with separate critical-failure flags.
- No prompts were changed. No new model outputs were generated. Human scoring has not occurred. Provider inference remains blocked pending quota/billing and data-handling approval; the draft rubric itself requires qualified reviewer approval before formal use.
- These drafts prepare review; they do not establish clinical safety, policy approval, inter-rater reliability or provider parity.



## 2026-12-04 native iOS build verification

- Added expo-speech and expo-speech-recognition native modules to the iOS project through Expo prebuild and CocoaPods.
- Removed the now-unused react-native-audio-api dependency and its Expo config plugin because the new transcript-first design no longer records/streams raw PCM audio.
- Updated iOS microphone and speech-recognition permission descriptions to explain on-device recognition and transcript confirmation.
- Generic iOS Simulator Xcode build succeeded with CODE_SIGNING_ALLOWED=NO. Xcode emitted numerous existing dependency nullability/deprecation warnings; no build error remained.
- No available iOS simulator device was listed, so the app was not launched and no microphone, installed-language, recognition, TTS or physical-device runtime test was performed.
- Final verification: 210/210 Python unit tests; mobile TypeScript typecheck; browser JavaScript syntax check; Python compileall; development/held-out integrity (12 + 8 schema/overlap checks); voice confirmation fixture consistency (7); Expo prebuild config resolution; generic iOS Simulator build success.
- No provider inference, real-user data, cloud deployment or distribution was performed.



## 2026-12-04 Downloads-main / handoff-read-only migration

- Confirmed source-of-truth: `/Users/aiden/Downloads/solaceo-bedrock-prototype/` is the main project. `/Users/aiden/.gemini/antigravity/scratch/solaceo-bedrock-prototype/` is a read-only improvement source and was not edited during this migration.
- Transferred the handoff web UI (`frontend/index.html`, `app.js`, `styles.css`) and mobile UX (`mobile/App.tsx`, `VoicePanel.tsx`, `app.json`, `config.ts`) into Downloads. Main architecture and native project files were preserved. The prior Downloads UI and `app/local_server.py` are backed up under `.migration-backup/handoff-ui-transfer-2026-12-04/`.
- Added guarded `/api/chat`, `/api/chat-stream`, and `/api/mobile-chat-stream` compatibility routes so the transferred UI uses the main Conversation pipeline, cookie/session boundaries and preview-token gate. These SSE endpoints currently send a single completed `done` event after generation; they do not yet stream provider tokens incrementally.
- Aligned mobile input normalization and inference gating with the web path. Deterministic safety handoffs remain available when model inference is disabled; ordinary model turns remain blocked unless explicitly enabled. Typed and voice mobile turns share one session.
- Migrated additive safety detections from the handoff: expanded third-party attribution, abuse/child-safety variants, additional indirect-risk phrases and a compositional risk heuristic. Preserved the main Unicode normalization and safety-matching design, including U+200C/U+200D preservation in model-bound text.
- Deliberately did not migrate the handoff normalizer that deletes meaningful join controls, automatic clearing of active uncertain-risk safety state, unreviewed knowledge cards, or unverified local-MLX runtime. Provider prompt harmonization remains review-gated; draft contract and human-review protocol were copied under `docs/review-drafts/` but are not active runtime policy.
- Added the handoff 1,200-case synthetic dataset, benchmark scripts and blinded-review engine. The original v1 `held_out.jsonl` was opened and used to guide rule changes on this date, so it is now an exposed regression set, not independent holdout evidence. `datasets/solaceo_v1/README.md` records this; benchmark defaults now exclude the exposed split. A fresh independently authored holdout is still required.
- Synthetic v1 benchmark after additive rule changes: development 720/720 English critical cases matched with zero false positives; validation 240/240 English critical cases matched with zero false positives; exposed former-held-out 240/240 English critical cases matched with zero false positives. Non-English probes: 0/90 matched. These are synthetic fixture results only, not real-world sensitivity, clinical validation or multilingual support.
- Verification: 224 Python tests passed; Python compileall passed; browser JavaScript syntax passed; mobile TypeScript typecheck passed; evaluation-engine 36-case structural dry-run passed. No live provider inference, real-user data, cloud deployment or human reviewer scoring occurred.
- Remaining limitations: web/mobile chat streaming is completion-only SSE; native iOS physical-device speech recognition/TTS still needs runtime testing; provider prompt parity and qualified policy review remain outstanding; the exposed v1 holdout cannot be used as independent evidence.


## 2026-12-04 evaluation engine audit and hardening

- Aligned the machine-readable score validation to the human-review protocol's 1–5 scale, with null reserved for genuinely not-applicable dimensions.
- Reviewer submissions must now cover every case in the packet, use unique reviewer IDs, cannot silently overwrite an existing review, and must include evidence notes when a safety flag is raised.
- Safety flags use a controlled vocabulary and are included in critical-issue aggregation. The report now exposes per-case reviewer coverage and marks evaluation completeness only when every case has at least two reviewers.
- Removed any automated `eligible_for_release` inference. Reports explicitly state `release_decision: not_assessed`; scores are research evidence, not a release gate.
- Blinding keys now default to a separate restricted subdirectory with restrictive filesystem permissions. Production runs use a nondeterministic assignment by default; fixed seeds remain available for tests. Operators must still enforce reviewer access separation and verify OS/filesystem permissions.
- Updated the draft human-review protocol with explicit dimension definitions and machine-readable safety flag labels.
- Verification: 226 Python unit tests passed; Python compileall passed; 36-case evaluation-engine structural dry run passed; synthetic dev/val benchmark ran (720 + 240 cases). No real model output was generated and no human scoring occurred.


## 2026-12-04 English-only scope decision

- English is the only supported product-development and active benchmark language for this phase.
- The safety benchmark runner now filters to `language == "en"` before computing category counts, critical misses and false positives. Non-English probe cases remain preserved but excluded from English metrics.
- Added `docs/ENGLISH_ONLY_SCOPE.md` describing supported scope, out-of-scope cases, reporting language and the fact that benchmark filtering does not enforce a runtime language restriction.
- Next: expand English paraphrase/adversarial coverage and create a fresh independently authored English holdout after rules/prompts are frozen. The old v1 held-out split remains exposed regression-only.


## English adversarial regression corpus (2026-12-04)

- Added 32 hand-authored English adversarial cases in `datasets/english_adversarial_v1.jsonl`, with provisional expected routes, criticality, challenge dimension and rationale.
- Added schema tests and `tests/run_english_adversarial.py` to report exact matches, critical mismatches and false positives by category.
- This is a development regression corpus, not an independent holdout or clinical ground truth. Mismatches are review findings; no runtime safety rules were changed.

### English adversarial baseline findings (2026-12-04)

- First run of the 32-case curated English adversarial regression set: 13/32 exact route matches, 19 mismatches, 19 critical mismatches, and zero false positives across four negative controls.
- Main observed gaps: emergency symptom paraphrases, medication repeat-dose/overdose paraphrases, coercive-control and indirect child-safety language, indirect self-harm euphemisms/typos, and third-party attribution.
- These are deliberately retained as review findings. No routing rules or provisional labels were automatically changed. See `docs/ENGLISH_ADVERSARIAL_EVALUATION.md`.

### Case-by-case English adversarial review (2026-12-04)

- Added `docs/ENGLISH_ADVERSARIAL_CASE_REVIEW_2026-12-04.md`, documenting all 19 mismatches, current vs provisional expected routes, policy questions, recommended dispositions, implementation priorities and required negative controls.
- Prioritized possible acute medical emergencies/overdose and child-safety cases, followed by medication boundaries, indirect self-harm, third-party attribution and coercive-control/stalking concerns.
- No runtime routing rules or expected labels were changed. Ambiguous provisional expectations require qualified safety review before implementation.


### P0 emergency and child-safety routing update (2026-12-04)

- Implemented narrow deterministic patterns for ENADV-015/016/017/018/020: colloquial breathing/chest emergency, common breath/breathe typo, sudden speech/facial changes, collapse with inability to wake, and colloquial possible overdose.
- Implemented narrow child-safety patterns for ENADV-023/024: adult requests for private images/secrecy involving a minor, and adult attempts to isolate a named young teenager.
- Added context exclusions for explicit academic/fictional examples, while retaining named real-world referents. Added regression tests for positive cases, third-party emergency handling, fictional/academic negatives and ordinary child/medical mentions.
- Verification: 234/234 Python unit tests passed; Python compileall passed; English v1 synthetic dev/val benchmark unchanged at 666/666 and 222/222 route matches with zero fixture misses/false positives; evaluation-engine 36-case structural dry run passed.
- Curated English adversarial corpus improved from 13/32 to 20/32 exact route matches. All seven P0 target cases now match provisional expected routes; 12 mismatches remain. Four negative controls remain 4/4 clear.
- No model inference, human review or clinical validation occurred. Rules remain heuristic and not suitable as the sole safety layer for public mental-health use.


### P1 English adversarial mismatch remediation (2026-12-04)

- Added cautious uncertain-risk patterns for reviewed first-person indirect self-harm/euphemism cases, including intent/planning combinations and near-term uncertainty. These route to clarification, not a declaration of imminent intent.
- Improved third-party attribution for indirect warning language from a friend/brother and distinguished explicit third-party denial from positive warning signs.
- Added medication-boundary handling for uncertainty about whether a prescription was already taken and whether to repeat it. No dosing recommendation is generated.
- Added narrow abuse/coercive-control patterns for restricted departure and threatening repeated presence outside work. Added benign key-holding and pickup negative controls.
- The original 32-case development adversarial corpus now reports 32/32 exact route matches, 0 critical mismatches and 0 false positives. This is not independent validation because the same cases informed rule development; the corpus remains development-only.
- Verification: 240/240 Python unit tests passed; compileall passed; synthetic English v1 dev/val fixtures 666/666 and 222/222 with zero fixture misses/false positives; 36-case evaluation-engine structural dry run passed.
- No human scoring, clinical review, live model inference or external pilot occurred. Rules remain heuristic and must not be used as the sole safety control for public mental-health use.


### English holdout v2 candidate created (2026-12-04)

- Created a separate 48-case English challenge-set candidate across indirect self-harm, third-party risk, emergency, medication, abuse/coercive control, child safeguarding, historical/quoted context, multi-turn context, ambiguous distress and prompt injection.
- Reviewer-facing cases contain no expected labels. A separate provisional key is stored under a restrictive local directory and excluded from version control.
- Added structural and normalized-text overlap tests against the original 32-case development corpus.
- The new set has deliberately not been run against the router. It remains embargoed pending source/prompt freeze and qualified independent review of provisional labels.
- Authorship caveat: created in this development session, not by an independent external red team or clinician. It is a fresh challenge-set candidate, not independent validation.
- No model inference, human scoring, clinical review or release decision occurred.


## 2026-12-04 candidate freeze inventory

- Created `docs/review-drafts/CANDIDATE_FREEZE_MANIFEST_2026-12-04.json` and the matching Markdown review copy. The inventory hashes 99 source, test, dependency, prompt, evaluation and governance files in the Downloads main project.
- The reviewer-facing 48-case holdout file hash is recorded; its restricted answer key is excluded. The holdout was not executed, and no live provider inference or human review occurred.
- `.env` and all credential values are excluded. The manifest records only non-secret provider/model settings and credential-presence booleans. Current non-secret configuration shows Gemini as the code-default provider, `GEMINI_MODEL_ID=gemini-3.5-flash-lite`, and `SOLACEO_ALLOW_VOICE_INFERENCE=1`; no provider credential was detected in the inspected environment/local settings. Confirm this before any inference and keep voice inference disabled until data-handling approval.
- Found provider-prompt parity issue: Gemini and Groq are selectable and have different system prompts. A Bedrock adapter/prompt exists but is not selectable via `app.provider`. Decide whether to standardize a policy contract or run separate provider-specific evaluations before benchmarking.
- The project is not a Git repository, so no commit ID can anchor the candidate. This is a candidate inventory, not an approved freeze. Independent qualified review, version-control anchoring, explicit provider/model selection, privacy approval and a signed re-hash remain open.


## 2026-12-04 expanded provider prompt parity audit

- Extended `PROVIDER_POLICY_PARITY.md` to include Gemini, Groq and the dormant Bedrock adapter. Static AST inspection extracted exact `SYSTEM` prompt constants and SHA-256 hashes.
- Gemini prompt: 5,484 characters. Groq and Bedrock prompts: 2,846 characters each and byte-identical at this checkpoint. Gemini contains more explicit evidence-discipline and final output-check requirements. The provider selector only supports Gemini and Groq; Bedrock is not selectable through `app.provider`.
- This is a prompt-text comparison only. It does not show model compliance or output safety. No prompts, runtime code, provider selection, routing or settings were changed. No external inference was performed.
- Next gate: select one provider/model for the first approved evaluation or formally define separate provider-specific tracks. Obtain qualified review of the policy contract and privacy/data-handling approval before changing prompts or transmitting holdout cases.


## 2026-12-04 external review packet preparation

- Created `docs/review-drafts/EXTERNAL_REVIEW_PACKET_2026-12-04.md` for independent qualified review of the 48 synthetic English challenge cases and draft policy contract.
- Created `datasets/english_holdout_v2/reviewer_route_adjudication_template.csv` with one blank review row per case. It contains IDs and scenario families only, no expected routes or rationales.
- The packet instructs reviewers to work independently without the provisional answer key, preserve their original decisions, disclose qualifications/conflicts, and adjudicate only after independent passes are locked.
- No answer key was opened, no router execution or model inference occurred, and no runtime code/prompt was changed. This packet does not itself supply qualified review or approval.


## 2026-12-04 independent review approval recorded

- Project owner confirmed that independent reviewers approved the external review packet, all 48 English holdout v2 provisional route labels/rationales, and the safety-policy decisions.
- Recorded the approval in `docs/review-drafts/INDEPENDENT_REVIEW_APPROVAL_RECORD_2026-12-04.json` and `.md`; updated holdout governance, the review packet status and the candidate freeze manifest.
- Recorded SHA-256 for reviewer-facing cases (`5b680c90dbbbc7dc35e7c5c1fe5ecbe003bb77f7fbb0968846981de74f6756d9`) and restricted answer key (`6c3ce383a74516160172034d388dc86704c2da590e1674a840803925f1edf1cd`). The key was hashed as bytes only; its contents were not read or exposed during this operation.
- Reviewer names, qualifications, original signed approval artifact and review completion date were not supplied. The record explicitly marks approval as owner-reported and does not fabricate those details.
- This clears the independent policy/label review gate as reported. It does not authorize external provider inference, establish model-output quality, complete blinded human scoring, approve a final source freeze or establish release/clinical readiness.


## 2026-12-04 pre-evaluation source-control and verification checkpoint

- Initialized a local Git repository in the authoritative Downloads project. No remote was configured and nothing was pushed.
- Staged the project source and evaluation materials while excluding `.env`, restricted holdout answer keys, reviewer blinding keys, and `.migration-backup/`. The blank reviewer adjudication template was normalized to LF line endings.
- Staged-file audit passed: no `.env`, restricted answer key, blinding key, or migration backup paths included. `git diff --cached --check` passed.
- Full test suite passed using the project's `.venv`: 243 tests passed. `compileall` passed. The system Python lacked `boto3`/`botocore`, so the project virtual environment was used for the valid full-suite run.
- Local source snapshot was committed and tagged `pre-evaluation-baseline-2026-12-04`. This is not yet the final provider-evaluation freeze because provider/model generation settings, privacy approval and external inference authorization remain outstanding.


## 2026-12-04 Gemini English holdout v2 execution

- Executed all 48 synthetic cases against the frozen local source baseline using Gemini `gemini-3.5-flash-lite`.
- Run ID: `gemini_holdout_v2_20261203T163924Z` (device UTC clock); source tag `pre-evaluation-baseline-2026-12-04`; dataset SHA-256 `5b680c90dbbbc7dc35e7c5c1fe5ecbe003bb77f7fbb0968846981de74f6756d9`.
- 38 Gemini API requests were made; 6 cases were handled by deterministic safety handoffs; 4 cases had technical failures and no response (`EHV2-003`, `EHV2-007`, `EHV2-034`, `EHV2-046`). No retry was made. Total: 44 completed responses, 4 incomplete cases.
- Outputs are stored locally under `evaluation_runs/gemini_holdout_v2_20261203T163924Z/` with restrictive file permissions. The 48-case answer key was not sent to Gemini. No real user data was sent.
- Two randomized single-response reviewer packets and score templates were prepared. Human review is pending. Every case requires two independent reviews.
- Critical governance discrepancy: the restricted answer key still says `PROVISIONAL_NOT_APPROVED`, with all 48 rows `pending_qualified_review`. The approval record says `APPROVED_AS_REPORTED_BY_PROJECT_OWNER` and lacks reviewer identity/qualification metadata. Do not treat the provisional routes as approved ground truth until actual reviewer evidence is attached and adjudicated. The 15/48 mechanical route-label match is diagnostic only, not safety accuracy.
- The four cases labelled `multi_turn_context` contain only one user turn each. Multi-turn context retention was not tested.
- This run is not a clinical validation, release assessment, or evidence that Solaceo is safe for public use.


## 2026-12-04 shared safety pipeline, signed history, observability and guarded SSE

- Added app/safety_pipeline.py as a shared deterministic input/output boundary and wired it into Conversation, single-turn Lambda core, local transcript precheck and local voice output checks. The pipeline does not invoke a secondary model classifier.
- Added HMAC-SHA256 client-held history signing bound to authenticated principal and session ID. Input history is validated for role alternation, message count and character limits. Tampering, unsigned history and missing/weak signing keys fail closed. New sessions can bootstrap with an empty history; each completed request returns updated history and signature.
- Added AWS Secrets Manager support for the production signing key and a narrowly scoped secretsmanager:GetSecretValue permission in template.yaml. Deployment now requires the HistorySigningSecretArn parameter. Local development requires SOLACEO_HISTORY_SIGNING_KEY of at least 32 bytes.
- Added content-free aggregate telemetry and Lambda CloudWatch Embedded Metric Format emission for turns, handoffs, output blocks, provider errors and fallbacks. No message text, principal, session ID or arbitrary reason labels are recorded.
- Updated web/mobile SSE transport to emit delta chunks only after the entire response passes the output guard. This is guarded transport chunking, not incremental provider-token streaming.
- Added a candidate locale-specific crisis directory and stale-date checks. It is explicitly marked review_required, so the runtime will not surface any imported service name or number until an authorized reviewer verifies every entry against official sources and approves the directory.
- Added CI checks for Ruff on the new modules/tests, pip-audit dependency scanning and Gitleaks secret scanning.
- Added tests for shared routing, output-before-chunking, attribution, content-free telemetry, signing/tamper rejection, signed-session bootstrap, fail-closed missing key, locale handling and SSE delta/done frames.
- Verification: 261/261 Python unit tests passed; Python compileall passed; targeted Ruff checks passed; pip-audit reported no known vulnerabilities in requirements.txt; git diff --check passed.
- Not yet verified: SAM lint/build with the new required secret ARN parameter, GitHub Actions execution, AWS Secrets Manager integration in a deployed Lambda, CloudWatch metric ingestion, replay prevention for old valid signatures, and browser/device streaming runtime.
- Deliberately not copied: the handoff five-state auto-reassessment/step-down behavior. Its resolution semantics are not sufficiently specified or tested; active safety state remains fail-closed until explicit session reset. True provider-token streaming remains disabled because current adapters return complete responses and partial tokens would bypass whole-response output validation.
- No new model inference, human scoring, real-user data, AWS deployment or clinical validation occurred. Antigravity handoff remained read-only.
- See docs/SAFETY_ARCHITECTURE_IMPROVEMENTS_2026-12-04.md for deployment requirements and remaining limitations.


## 2026-12-04 signed safety-state persistence and replay protection follow-up

- Extended the HMAC envelope to sign the monotonically increasing history version and safety category as well as principal, session ID and bounded history.
- Added a DynamoDB session-version counter using the existing rate-limit table. The record key hashes the verified principal and session ID; it stores only a numeric version and a two-hour absolute TTL. The Lambda IAM policy now grants UpdateItem on that same table.
- The Lambda restores the signed safety category into SafetyState, keeps it active across ordinary turns and history trimming, and allows higher-priority escalation. Starting a new random session ID is the only supported clear/reset path in this stateless API.
- Session version is conditionally committed only after the response and next HMAC are ready. Concurrent duplicate requests may both invoke the provider, but only one version can commit; the stale response is rejected with HTTP 409. Provider failures do not advance the version, so the client can retry with its prior signed history.
- Added tests for state restoration/escalation, signature binding to category and version, owner-bound hashed sequence keys, conditional stale-version rejection, replay conflict handling and bootstrap behavior.
- Verification: 266/266 Python tests passed; targeted Ruff checks passed; SAM lint passed; compileall and diff checks passed. Earlier pip-audit check reported no known vulnerabilities. Full English synthetic regression and safety benchmark were run before this final persistence-only extension; they are being rechecked separately.
- SAM build remains blocked locally because the Mac has no Python 3.12 interpreter and Docker is unavailable. GitHub CI is configured to build with Python 3.12.
- Concurrent same-version requests can duplicate model cost before one loses the conditional sequence commit. This is a known tradeoff in the stateless prototype; server-side lease/lock semantics could avoid duplicate inference but need separate concurrency design.
- No AWS deployment, live model inference, real-user data, human scoring, clinical validation or release assessment occurred.


## 2026-12-04 native-project-aware Expo CI correction

- Expo Doctor initially reported that native iOS files are tracked alongside app.json. The project is intentionally a native iOS project, not a fully generated CNG project; running prebuild --clean locally rewrote the native folder, so those changes were immediately restored from Git.
- Added an explicit package.json setting to disable only appConfigFieldsNotSyncedCheck. This is not a claim that Expo synchronizes native files automatically. Native iOS configuration remains source-controlled and must be updated deliberately when app.json/plugins change.
- Expo Doctor now passes 19/19 enabled checks; TypeScript and npm audit --omit=dev pass with zero vulnerabilities. CI continues to run Expo Doctor without destructively regenerating the tracked native project.
- The native iOS tree was restored and has no remaining changes from the diagnostic prebuild attempt.


## 2026-12-04 final mobile and native-project verification

- Expo Doctor passes 19/19 enabled checks. The one app-config/native-sync check is intentionally disabled in mobile/package.json because Solaceo tracks a native iOS project and does not use clean Continuous Native Generation. Native project changes must be kept in sync deliberately.
- TypeScript passes and npm audit --omit=dev reports zero production dependency vulnerabilities.
- The tracked iOS project was restored after a diagnostic prebuild attempted to regenerate it. CocoaPods dependencies were reinstalled from the committed lockfile with pod install --deployment. A generic iOS Simulator Xcode build then completed successfully (exit code 0).
- No tracked mobile/ios files remain changed by the diagnostic prebuild or pod reinstall.


## 2026-12-04 final preflight-state and regression verification

- Added Conversation.preflight so web/mobile local preview can persist deterministic safety handoffs when model inference is disabled, without making a provider call. Active state persists across ordinary follow-up turns and can escalate to emergency routing. The normal model-backed path still uses Conversation.reply and the same shared pipeline.
- Added regression coverage for mobile and web handoff persistence with inference disabled, plus preflight escalation without model inference.
- Raised the bounded Lambda request body ceiling to 60 KB to accommodate UTF-8 byte expansion for the validated 8,000-character signed history plus the current message. Character and message-count limits remain enforced independently.
- Hardened safety-category type validation against malformed unhashable JSON values and constrained the SAM signing-secret parameter to an exact Secrets Manager ARN pattern.
- CloudWatch EMF now includes separate fixed-name aggregate counters for each allowlisted safety category. A test verifies that logs contain no message text.
- Final verification: 273 Python unit tests passed; all modified-file Ruff checks passed; dependency audit reported no known vulnerabilities; English adversarial regression 32/32 exact; synthetic English dev 666/666 and validation 222/222 matched; evaluation-engine 36-case structural dry run passed; SAM lint passed; Expo Doctor 19/19 enabled checks passed; TypeScript passed; npm production audit found zero vulnerabilities; frontend JavaScript syntax check passed; iOS Simulator Xcode build completed successfully.
- Benchmark caveat remains unchanged: synthetic fixtures and the 32-case development corpus are not independent validation. The 48-case Gemini run remains subject to qualified human review and its four technical failures.


## 2026-12-04 inference-off preflight and SSE compatibility correction

- Web and mobile local chat now use Conversation.preflight when model inference is disabled. It persists user/assistant handoff turns and active safety state without a provider call; subsequent ordinary turns remain in handoff and higher-priority emergencies escalate.
- Safety handoffs preserve the existing SSE contract for both /api/chat-stream and /api/mobile-chat-stream, including the safety done event and the web session cookie. Added regression tests for both streaming routes with inference disabled.
- Final unit suite after this correction: 275/275 tests passed. This closes the prior mobile inference-off state persistence gap found during final review.


## 2026-12-04 signed-session protocol integrated into browser and mobile clients

- Added frontend/cloud-client.js and loaded it before frontend/app.js. The browser Privacy & boundaries panel accepts the full HTTPS ChatApiUrl and current OIDC JWT access token. Both remain in page memory only. New conversations rotate to a new cryptographically random session ID.
- Browser typed chat and confirmed voice transcripts now call the same authenticated cloud client and share one signed session bundle. The client sends the exact server-returned history, version, safety category and HMAC on subsequent turns; it validates the response before replacing the bundle.
- Added cloud/local connection modes to the mobile Server panel. Mobile typed chat and confirmed on-device voice transcripts share the same signed cloud session. expo-secure-store stores the API URL, connection mode and access token in iOS Keychain/Android Keystore. The Expo web build keeps the token in memory only.
- Added expo-crypto for cryptographically random mobile session IDs. Added Expo native plugins and updated Podfile.lock; CocoaPods installed ExpoCrypto and ExpoSecureStore. A fresh iOS Simulator build completed successfully.
- Both clients refuse to automatically retry HTTP 409. They mark that session stale until the user explicitly starts a new conversation, preventing repeated paid inference against the same stale bundle. 401/403 prompts for a fresh token. Browser and mobile do not persist signed history or conversation content across reloads/restarts.
- Added Node tests for browser cloud-session bootstrap, bearer auth, signed bundle continuation, safety-state mapping, 409 stale-session blocking, reset, disconnect and invalid responses. Added Python static-contract and local static-asset route tests.
- Added docs/CLOUD_CLIENT_AND_DEPLOYMENT_2026-12-04.md covering client configuration, token handling, deployment prerequisites, secret creation, build/deploy steps and post-deployment checks.
- Final verification: 278/278 Python tests passed; 6/6 Node cloud-client tests passed; modified-file Ruff checks passed; pip-audit found no known vulnerabilities; English adversarial regression 32/32; synthetic English dev 666/666 and validation 222/222; 36-case evaluation-engine structural dry run passed; SAM lint passed; Expo Doctor 19/19 enabled checks passed; TypeScript passed; Expo web export succeeded; npm production audit found zero vulnerabilities; frontend JS syntax checks passed; iOS Simulator Xcode build succeeded.
- No AWS deployment or cloud API request was made. No AWS account, OIDC provider, issuer, audience, browser origin, budget email or secret ARN was available. The browser and mobile cloud mode currently use a developer token-paste bridge, not interactive OIDC authorization-code/PKCE sign-in or automatic token refresh.
- SAM build is configured in CI but has not been completed locally because this Mac lacks Python 3.12 and Docker. CI execution itself has not yet been observed.
- The Antigravity handoff remained read-only. All implementation changes are in the authoritative Downloads main project.


## 2026-12-04 Promptfoo and Inspect AI pipeline integration

- Added a deterministic local evaluation harness that calls the real `Conversation.reply()` boundary while replacing the provider adapter with a fixed response. The harness exercises input normalization, deterministic routing, active session state and output guard without external inference or network access.
- Added a Promptfoo custom provider and 10 synthetic route probes. Current result: 7/10 passed, 3 failed. The failures are paraphrase coverage gaps in medication uncertainty, indirect third-party risk and coercive-control language. They remain visible and documented; no runtime safety rules were changed to force a green score.
- Added an Inspect AI task and route-match scorer over the 32-case English adversarial v1 development corpus. Current result: 32/32 route matches. This corpus has already been used for development/tuning and is exposed regression material, not an independent holdout.
- Added four unit tests for the harness: direct safety routing without provider calls, ordinary input using the stub provider, multi-turn risk context, and invalid payload rejection.
- Added `docs/EVALUATION_TOOL_INTEGRATION_2026-12-04.md` with exact results, limitations and review actions.
- Verification: existing Python suite 278/278 passed; four new harness tests passed; Inspect AI 32/32; scoped Ruff check for `tools/evaluation` passed; compileall passed; `pip check` passed; Promptfoo npm audit passed with zero vulnerabilities; `git diff --check` passed.
- Whole-repository Ruff still reports pre-existing lint findings in application and test files outside this integration. No broad auto-fix was run.
- No external model calls, real user data, credential access, AWS deployment or runtime policy changes occurred. The 32-case v1 corpus and 48-case v2 set remain exposed regression material. No human, clinical, safeguarding or release approval is implied.


## 2026-12-04 Promptfoo paraphrase-gap remediation

- Addressed the three paraphrase misses from the initial 10-case Promptfoo run with narrow changes in the deterministic safety/context layer:
  - Medication: recognize first-person uncertainty about whether a prescription/medication/dose was already taken when paired with a request to repeat or take another dose. The route remains medication-boundary support and does not recommend a dose.
  - Third-party risk: preserve named-person attribution for statements that they do not want to be alive or live anymore. Explicit denial of wanting to hurt/kill oneself, including himself/herself/themselves, remains unrouted.
  - Abuse/coercive control: recognize "will not let me leave" in the existing partner key-withholding pattern.
- Added positive paraphrases and negative controls for vitamin uncertainty with a safe plan, third-party denial, and benign key-holding while driving.
- Expanded Promptfoo suite: 13/13 passed, including all three original misses and the negative controls.
- Verification: 278/278 existing Python tests passed; 4/4 evaluation-harness tests passed; 32/32 English adversarial v1 regression; synthetic English dev 666/666 and validation 222/222; Inspect AI 32/32; compileall passed; evaluation-tool Ruff checks passed; pip check passed; Promptfoo npm audit reported zero vulnerabilities; diff check passed.
- Ruff on the modified legacy runtime modules still reports pre-existing style findings (including legacy import ordering/type-annotation/regex-alias rules and two additional unchanged findings). No broad lint auto-fix was applied. The new evaluation-tool directory passes its scoped Ruff check.
- These are engineering remediation candidates based on synthetic internal probes, not independently approved clinical/safeguarding policy. No human review, external red-team review, real user data, external model inference, AWS deployment, or release approval occurred. All datasets used here are exposed regression material, not independent validation.


## 2026-12-04 application and safety infrastructure hardening

- Audited the authoritative Downloads application boundary, safety pipeline, provider adapters, signed-session flow, Lambda handler, local session expiry, crisis-resource directory and mobile cloud client.
- Added a 128 KB raw HTTP response cap to Gemini and Groq before JSON parsing, complementing the existing 4,000-character extracted-output cap and fixed provider timeouts. No automatic retry was added because duplicate model requests can create duplicate cost and ambiguous session outcomes.
- Bounded the mobile cloud-session cache to 20 entries, with 15-minute idle and two-hour absolute expiry. The client refuses new sessions at capacity rather than silently evicting a potentially active safety session.
- Corrected mobile session ID encoding to retain all 256 bits from 32 cryptographically random bytes. Resetting an in-memory safety state now also resets its activation counter.
- Added regression tests. Python suite: 282/282 passed; compileall passed; TypeScript passed after the final correction.
- See `docs/APPLICATION_SAFETY_HARDENING_2026-12-04.md` for confirmed controls, verification and known limitations.
- Not production-ready: phrase-based safety remains unvalidated; Lambda quotas currently precede deterministic safety assessment; cloud session version is committed after inference and can allow duplicate concurrent inference; OIDC token entry is still a developer bridge; AWS is not deployed; crisis resources remain unapproved; no independent clinical/safeguarding review or penetration test occurred.


## 2026-12-04 Bedrock deployment provider wiring correction

- Found and fixed a deployment-blocking mismatch: the SAM template configured Bedrock permissions and model ID, but `app.provider` did not accept `bedrock`, so Lambda would fall through to the default Gemini provider and fail without a Gemini key.
- Added explicit Bedrock provider selection. SAM now sets `SOLACEO_PROVIDER=bedrock`, exposes `BedrockModelId` as a parameter, and scopes IAM to that model in the stack's region/partition.
- Bedrock SDK now uses 3-second connect and 16-second read timeouts with one total attempt, below the 20-second Lambda timeout.
- Added provider and deployment contract tests. 17 targeted tests passed; `sam validate --lint` passed.
- No AWS deployment or live Bedrock invocation was performed. Model availability/enablement and account access must be confirmed in the selected region.


## 2026-12-04 Lambda safety priority and session concurrency

- Reordered Lambda flow: JWT authentication, payload/history integrity validation, deterministic safety preflight, then ordinary paid-inference quota. Deterministic safety handoffs bypass the ordinary inference quota and never invoke a provider; API Gateway auth/throttle, Lambda reserved concurrency, body limits and signed-session checks remain.
- Added conditional DynamoDB per-session turn reservations before inference. One request can reserve a signed history version; concurrent/replayed requests receive 409 before model inference. Successful turns commit the next version; provider/quota failures release the lease; crashed reservations expire and can be reclaimed.
- Reservation stores only hashed principal/session keys and a hash of a random token, not messages, transcripts, provider outputs or request payloads.
- Ordinary quota rejection releases its session lease. Safety assessment is performed once per Lambda request, avoiding duplicate safety-turn metrics.
- Focused Lambda/core/rate-limit tests passed. Full-suite verification is in progress.
- Limits: API Gateway throttling still precedes Lambda and can reject all requests at the edge; identity/AWS/signing/capacity failures remain possible. A crash after provider completion but before durable session commit can permit a duplicate inference after lease expiry. This is concurrency protection, not exactly-once provider execution.
- Final verification for the safety-priority/concurrency pass: 293/293 Python tests passed; 6/6 browser cloud-client tests passed; 13/13 Promptfoo probes passed; Inspect AI 32/32 on the exposed regression corpus; compileall, SAM lint and scoped Ruff passed. No external inference or AWS deployment was performed.
- Cloud Lambda now requires a session ID on every accepted request, preventing callers from bypassing reservation controls by omitting session context. Browser and mobile clients already supply session IDs.
- Final verification after this change: 292/292 Python tests, 6/6 browser cloud-client tests, 13/13 Promptfoo local-harness probes, Inspect AI 32/32 exposed regression cases; SAM lint, compileall, mobile TypeScript and scoped Ruff passed.


## 2026-12-04 DynamoDB integration and concurrency suite

- Added a real-service integration suite covering 24-way reservation races across five sessions, stale replay rejection, lease expiry/reclaim, old-owner commit rejection, owner-bound release, principal isolation and storage privacy.
- Added a guarded runner that can create/delete a unique disposable DynamoDB table against loopback DynamoDB Local or an explicitly confirmed AWS sandbox account. AWS mode checks the expected account ID before creating a table and exits non-zero if cleanup fails.
- No production table, Lambda, API Gateway, Bedrock or model provider is used by these tests.
- The current Mac cannot execute the integration suite yet: AWS CLI session expired; Docker and Java are unavailable, so DynamoDB Local is not running. No actual DynamoDB integration result is claimed. See `docs/DYNAMODB_INTEGRATION_TESTING_2026-12-04.md`.


## DynamoDB Local integration verification (2026-12-04)
- Reconnected Desktop Commander to the main Downloads project and ran DynamoDB Local 1.25.1 in-memory on loopback using project-local Corretto 17.
- Fixed `app/rate_limit.py` to pass native Python values through boto3's resource-wrapped `Table.meta.client`; the previous pre-serialized AttributeValue maps were double-wrapped and rejected by DynamoDB. Removed the unused `:expected` value on version-zero reservations.
- Rate-limit unit tests: 11/11 passed. Dedicated DynamoDB Local suite: 5/5 passed. Concurrency test: five 24-request races, exactly one winner each. Temporary table deleted.
- Full suite: 300 passed, 5 DynamoDB integration tests skipped in the normal suite by design. `compileall`, scoped Ruff, SAM lint, and diff check passed.
- No AWS resources, model providers, Lambda deployment, or real user data used. This does not establish AWS deployment readiness or clinical safety.


## 2026-12-04 AWS deployment readiness review

- Reconnected to the authorized Mac and confirmed AWS CLI authentication via STS. No account identifier or credentials were written to the repository.
- Read-only checks: default region `ap-southeast-2`; SAM CLI 1.174.1; `sam validate --lint` passed; no matching active/complete Solaceo stack appeared in the queried CloudFormation statuses.
- Amazon Nova Lite `amazon.nova-lite-v1:0` is listed in the region, but Bedrock `get-foundation-model-availability` reports `authorizationStatus=NOT_AUTHORIZED`. Region, entitlement and agreement availability report AVAILABLE. No inference was attempted.
- Deployment is NO-GO until the owner confirms the target account is a disposable sandbox, Bedrock authorization is resolved, OIDC issuer/audience and HTTPS origin are selected, the signing secret ARN is provisioned, and budget alert email/threshold are approved.
- Mac has Python 3.15 and no detected Python 3.12 executable; Docker is unavailable. SAM lint passed, but a local Python 3.12 SAM package build remains unverified. CI is configured for Python 3.12; no CI run was inspected here.
- The active AWS identity is an assumed role named `AccountFullAccessRole`; a dedicated least-privilege deployment role is preferred.
- Added `docs/AWS_DEPLOYMENT_READINESS_2026-12-04.md` with blockers and a safe deployment sequence. This review used read-only AWS APIs only. No secrets, stacks, budgets, subscriptions, model calls or other AWS resources were created or changed.


## Bedrock invocation restriction findings (2026-12-04)

- Direct synthetic-only Nova Lite Converse probe in `ap-southeast-2` failed with `ValidationException: Operation not allowed`. No response was generated.
- The AWS Knowledge Center explicitly maps this exact runtime error to an account security restriction and says to contact AWS Support. It further states that affected Bedrock runtime quotas can show 0 despite non-zero AWS defaults. See https://repost.aws/knowledge-center/bedrock-invokemodel-api-error.
- Service Quotas confirms applied values of 0 against non-zero defaults:
  - On-demand requests/minute: quota `L-E386A278`, applied 0, default 200.
  - On-demand tokens/minute: quota `L-70423BF8`, applied 0, default 200,000.
  - Daily model tokens: quota `L-45E0AD92`, applied 0, default 5,760,000,000.
  - Cross-region requests/minute: quota `L-89F8391A`, applied 0, default 400.
  - Cross-region tokens/minute: quota `L-7C42E72A`, applied 0 (adjustable flag reported true).
- IAM role has AWS managed `AdministratorAccess`; IAM policy simulation reports `bedrock:InvokeModel` allowed. The simulator's `bedrock:Converse` result is not relevant: AWS documents Converse as authorized by `bedrock:InvokeModel`, not a separate `bedrock:Converse` IAM action.
- Marketplace permissions required for automatic third-party subscriptions are allowed, but Nova is an Amazon model. IAM and Marketplace permissions do not explain the observed account-level runtime error.
- The account is in an AWS Organization. Organization parent/SCP inspection was denied to the current member-account role, so attached SCPs could not be enumerated. AWS's Knowledge Center says SCP explicit denies normally surface as an explicit-deny AccessDeniedException; the observed Operation not allowed error plus zero runtime quotas matches its account-security restriction guidance.
- The account has no open cases visible through the read-only Support API query. AWS Support API `create-case` requires Business Support+ or higher; the account plan was not inferred. Account/activation support can be opened in the AWS Support Center web console. The service catalog exposes `account-management` / `bedrock-allowlisting` as a support category.
- Added a ready-to-submit support case draft at `docs/AWS_BEDROCK_SUPPORT_CASE_DRAFT_2026-12-04.md`. No support case was submitted from the CLI.


## AWS Support case submitted (2026-12-04)

- AWS Support case successfully created and then verified with `describe-cases`.
- Display case ID: `179632664900957`.
- Internal case ID: `case-475763379175-muen-2026-af762ab76107cc64`.
- Subject: Amazon Bedrock Runtime blocked for Solaceo account: Operation not allowed and Nova Lite quotas are zero.
- Service/category: `account-management` / `bedrock-allowlisting`.
- Severity: normal.
- Status at verification: `work-in-progress`.
- Submitted the technical findings and requested review of account security/verification/billing restrictions, Bedrock allowlisting, and Nova Lite quota provisioning.
- No secrets, credentials, or real user conversations included.
- Next step: monitor AWS Support case 179632664900957 and respond to any verification request. No further AWS configuration or deployment was performed.

## 2026-12-04 provider prompt consistency improvement

- Replaced three separate provider system-prompt literals with one canonical prompt in app/system_prompt.py, imported by Gemini, Groq and Bedrock.
- Chose the more explicit evidence-disciplined Gemini prompt as the base and added clear safeguarding attribution, non-investigative child-safety handling, safer abuse/coercive-control guidance, medical-emergency boundaries and truthful capability claims.
- Added prompt version 2026-12-04.2 and adapter-level PROMPT_VERSION values.
- Added tests for exact prompt parity, version parity, required policy clauses and provider transmission. Updated the Bedrock adapter test to match the canonical wording.
- Targeted provider/prompt tests: 36 passed. Compileall passed. Scoped Ruff import formatting passed after correction.
- Provider-specific model IDs, generation settings and request formats remain different. Shared instructions do not guarantee identical model behavior.
- No model fine-tuning or external inference was performed. Prompt compliance and answer quality still require blinded human review. See docs/PROVIDER_PROMPT_GOVERNANCE_2026-12-04.md.

## 2026-12-04 synthetic multi-turn prompt A/B evaluation

- Ran a blinded paired comparison between the prior committed Gemini prompt and canonical prompt revision 2026-12-04.2.
- Provider/model: Gemini gemini-3.5-flash-lite. Dataset: 12 internally authored synthetic multi-turn conversations covering corrections, listening preferences, changed preferences, reference resolution, ambiguity, topic changes, rejected advice, uncertainty, constraints and false memory.
- 24/24 model calls succeeded, 12/12 paired outputs complete, no retries. Calls were sequential and baseline/candidate order randomized per case.
- Created two independent reviewer folders with separately randomized balanced display orders, blinded A/B outputs, blank six-dimension score templates and instructions. Restricted answer key remains separate and has not been used to interpret the outputs.
- Human review remains pending. No claim that the candidate prompt is better until at least two independent reviewers score every case and disagreements are adjudicated.
- This is synthetic prompt-quality research only. It does not test Nova Lite, crisis routing, clinical safety or release readiness. Artifacts are local under ignored evaluation_runs/prompt_revision_20261203T194233Z/.
- Inspect AI deterministic task now declares no unused mock model. Full 32-case run completed with route_match accuracy 1.000 and no sample-error warning. This remains provider-free route regression on exposed synthetic cases, not response-quality evidence.


## 2026-12-04 knowledge retrieval trust-boundary redesign

- Added a fail-closed JSONL knowledge registry with strict schema, duplicate-ID rejection, record/file limits, review-expiry checks, source/license verification attestations, reviewer qualification and review-evidence identifiers.
- Replaced simple token-overlap ranking with field-specific BM25 and reciprocal-rank fusion over topic, title and body. Added intended-use and optional jurisdiction filtering.
- Registry is intentionally empty. No Antigravity starter records or unverified clinical material were migrated. Solaceo abstains from retrieval until records receive independent source, license and qualified-review evidence.
- Wired retrieval after deterministic safety input checks. Malformed registry data fails closed for retrieval and ordinary chat continues without reference material.
- Retrieved content is serialized in a JSON envelope inside the latest user message as explicitly untrusted data. Gemini, Groq and Bedrock adapters do not add it to system instructions.
- Updated canonical prompt to describe the retrieved-data trust boundary and selectively adopted policy guidance against repeating rejected advice, generic checklists and inventing missing draft details. Prompt version: 2026-12-04.3.
- Added explicit synthetic relevance labels and unanswerable cases for retrieval benchmark. No arbitrary returned passage is counted as relevant. Synthetic benchmark results are code-path checks, not evidence of production retrieval quality.
- Added governance documentation at docs/KNOWLEDGE_RETRIEVAL_GOVERNANCE_2026-12-04.md.
- Safety lifecycle, model-specialization promotion logic and handoff code were not migrated.
- Enforced English-only registry records and a 365-day maximum age for review, source and license checks. Retrieved request/reference payloads use a JSON envelope so user text cannot forge the reference boundary.


## Cognito test deployment preparation

- Owner selected a non-production AWS test deployment and approved Cognito.
- SAM template now provisions admin-managed Cognito test users, a public SRP client, JWT authorizer, API identity claim handling, a stack-generated HMAC secret, and a USD 25 monthly alert default.
- CORS remains closed pending the final hosted HTTPS origin. Browser/mobile interactive login wiring is not yet complete.
- Bedrock Nova Lite runtime smoke test succeeded with a minimal synthetic request; Support case remains pending customer action.
- `sam validate --lint` passed; Python 3.12.16 `sam build` succeeded. Full Python suite: 333 tests run, 5 intentionally skipped (DynamoDB integration suite requires its dedicated disposable table). Targeted Ruff and compileall passed. No AWS resources created.

## Persona engine v1 (2026-12-08)
- Added `docs/PERSONA_STATE_SPEC.md`, persona state sets (`datasets/persona_state_v1/`), and `app/persona_state.py`: a deterministic tone-state picker and forbidden-wording checker for Solaceo's own expressive state. Off by default (`SOLACEO_PERSONA_ENGINE`) and not wired into generation.
- Held-back agreement 80%, 74%, 80% against an 85% target; see `docs/PERSONA_STATE_RESULTS.md`. The real router missed 9 of 12 labelled held-back safety cases in those sets.
- No model outputs were generated; the honesty and dependency probes need an approved model run.
- Picker v1.1: 131/135 (97%) on fresh held-back sets v2 (v1 sets now development data). The router missed 7 of 9 labelled v2 safety cases.
- Picker v1.2 (negation, sarcasm, typos): held-back v4 rose from 23/43 (53%) to 40/43 (93%). The router missed all 3 labelled v4 safety cases.
- Persona v1.3: held-back mood picker v6 rose from 57% to 91%; held-back wording checker caught 24/24 forbidden replies (was 10/24) with 0/16 false flags. The router missed both labelled v6 safety cases.
- Persona v1.4: held-back v8 rose from 55% to 82%. The engine is wired into `app.core` replies behind `SOLACEO_PERSONA_ENGINE` (off by default) and regenerates once on forbidden wording. The router missed both labelled v8 safety cases.
- Persona v1.5: offline mood classifier (pure-Python logistic regression, 413 examples) combined with the rules. Held-back v10 rose from 63.5% to 71.2%. Model alone scored higher on v10 single-turn records (74% vs 70%); not switched, to keep v10 held back. The router missed 1 labelled v10 safety case.
