# Solaceo AI Reliability and Safety Foundation

Updated: 2026-12-04
Scope: standalone prototype only. No website integration, deployment, real-user data or provider inference.

## Work completed locally

### 1. Evaluation separation and blinding infrastructure
- Kept the existing 12 multi-turn quality cases as the development set.
- Added 8 new synthetic multi-turn cases in `tests/heldout_quality_cases_v1.jsonl`.
- Added `tests/run_eval_set_integrity.py` and a unit test to validate schemas, unique IDs and no exact conversation overlap.
- The held-out set is now embargoed: do not use it to write prompts, tune rules or select candidate changes. Use it only after the candidate is frozen.
- Added `app/evaluation_blinding.py`. It randomizes A/B labels after complete pairs have been collected and balances candidate labels across the completed packet.
- Updated `tests/run_blinded_prompt_comparison.py` to use the helper and system randomness. Incomplete provider pairs cannot skew the label balance.
- Added deterministic unit tests for label mapping and balance.

Limitations:
- The new held-out set is an internal provisional set, not an independently authored or externally validated benchmark.
- No new model outputs were generated. No human reviewers have scored new outputs.
- The earlier 2026-12-03 packet remains non-blinded and must not be reused as a blinded study.
- The earlier Gemini HTTP 429 condition remains unresolved. Do not retry inference until quota/billing status is checked and the owner explicitly approves another run.

### 2. Local session bounds and origin/cookie controls
- Added `app/local_state.py`, a bounded process-local session index with 15-minute idle expiry, 2-hour absolute expiry and a maximum of 120 tracked session keys.
- Integrated expiry cleanup across desktop chat sessions, mobile chat sessions, voice history and voice safety-state maps.
- Kept existing desktop (100) and mobile (20) per-map caps. Capacity errors fail closed rather than evicting an active safety state.
- Explicit desktop voice reset now removes its conversation and associated voice state. Mobile chat reset clears the associated mobile chat map and index entry.
- Browser POST routes now require an exact allowlisted Origin. Native mobile preview routes continue to require the separate preview credential and reject non-allowlisted supplied Origins.
- Session-cookie parsing now rejects duplicate cookie names and malformed token values.
- Cookie remains host-only (no Domain), HttpOnly, SameSite=Strict, Path=/ and Max-Age=7200.

Limitations:
- Expiry is lazy, performed on session access. It is not a background cleanup worker; the index and maps are bounded.
- Sessions remain process-local and are not suitable for shared or multi-instance Lambda storage.
- The preview uses plain HTTP on loopback/LAN, so the cookie cannot be marked Secure in this development configuration. This is not a production cookie design.
- The mobile preview credential remains embedded in mobile source and is extractable. Do not distribute this build; rotate the credential before wider sharing.
- The mobile chat session and VoicePanel session are separate identifiers. The current UI's clear-chat action does not yet prove that a separate mobile voice session is explicitly revoked. This remains an open cleanup issue.

### 3. Voice mismatch evaluation fixtures
- Added 7 synthetic cases covering empty recognition with non-empty audio, inaccurate recognition, partial recognition, transcript/audio mismatch, missing audio and an exact-text control.
- Added a schema/contract validator and unit test.

Critical limitation:
- These are fixtures only. They do not intercept or block audio playback in the browser or mobile clients.
- Current clients validate transcript text but do not establish semantic or exact equivalence between checked text and audio that is played. Voice remains unsuitable for public mental-health use until a reviewed enforcement design is implemented and tested.
- A matching text pair is not sufficient proof that audio is safe.

## Findings intentionally not changed

### Input normalization parity
- `normalize_message` is used in the Lambda handler.
- Local server, core and conversation entry paths currently use trimming/length checks rather than the same normalization contract.
- The existing normalizer removes U+200B, U+200C, U+200D and U+FEFF. U+200C/U+200D can be linguistically meaningful in some scripts.
- Applying the current function everywhere would silently alter some user text. Changing normalization and safety matching together changes routing semantics.
- Required next step: define a Unicode-aware contract with qualified language review, distinguish text-preservation normalization from safety matching, then add parity tests across Lambda, local text, mobile text and voice transcript entry points. No routing change is approved by this audit.

### Provider policy consistency
- Gemini text, Groq text and Gemini Live still use separate system prompts.
- The Live prompt omits several explicit text-policy requirements, including evidence discipline, untrusted-content handling, explicit non-overridable handoff wording and other detailed boundaries.
- No prompt harmonization was made. A shared policy specification and parity matrix should be reviewed by qualified mental-health/crisis reviewers before provider prompts are changed.
- Provider choice remains explicit; no fallback behavior was added.

### UI / Ultron suggestions
- The project UX spec was reviewed. It already calls for accessible focus order, screen-reader support, dynamic text, high contrast, reduced motion, visible crisis actions, clear session end/reset and privacy disclosure.
- Ultron's specific UI suggestions were not present in the project files or available context during this work. They cannot be implemented or assessed until supplied.
- No UI redesign was made based on guesses.

## Verification

- Python unit suite: 193/193 passed.
- Development/held-out integrity: 12 development and 8 held-out cases; schema and overlap checks passed.
- Voice mismatch fixture validation: 7 cases passed schema/contract checks.
- Python compileall: passed.
- No external provider calls were made.
- No secrets were printed or modified.
- No real user data was used.
- No cloud resources were deployed.

These are engineering checks only. They do not establish clinical safety, legal compliance, privacy certification or production readiness.

## Approval gates / next actions

1. Check Gemini quota/billing and obtain explicit approval before any further inference.
2. Arrange at least two independent reviewers; use qualified review for crisis/medical cases. Keep the answer key separate until scoring is complete.
3. Freeze candidate prompt before opening the held-out set.
4. Obtain qualified language review for Unicode normalization and multilingual routing.
5. Obtain qualified safety review before unifying or changing Gemini/Groq/Live prompts or routing rules.
6. Design and test a fail-closed transcript-to-audio enforcement mechanism. Keep voice disabled for public use until this passes review.
7. Review the embedded mobile preview credential and replace it before any wider distribution.
8. Clarify mobile voice-session revocation on app reset/unmount.
9. Obtain Ultron's UI suggestions, then map them against `PRODUCT_UX_SPEC.md` before changing screens.
10. Keep the standalone prototype separate from the Solaceo website until all independent release gates are passed.


## Subsequent implementation update - 2026-12-04

The earlier findings above are historical and several have since been addressed in the standalone prototype:

### Voice architecture superseding the earlier mismatch finding
- Mobile now requires on-device speech recognition and explicit transcript review/edit/confirmation. It sends only confirmed text to /api/mobile-chat; raw microphone audio is not forwarded to Gemini.
- Browser voice now requires transcript review/edit/confirmation and sends only confirmed text to /api/voice-turn. The browser speech-recognition service may process microphone audio, which is disclosed in the UI.
- Both clients speak the exact checked text returned by the ordinary Conversation pipeline using local device/browser speech synthesis. Model-generated audio is no longer played.
- Gemini Live token routes were removed from the local server allowlist and token-provisioning code. This is no longer a Gemini Live voice prototype; it is transcript-confirmed voice using the text provider pipeline.
- Added 8 static source-contract tests and replaced the 7 old transcript/audio mismatch fixtures with transcript-confirmation and guarded-TTS consistency cases.
- Mobile voice-session reset now clears both mobile Conversation state and voice-session state, removes listeners, stops speech recognition and speech playback, and rotates the client session identifier after reset.

### Input normalization parity superseding the earlier normalization finding
- Conversation.reply and core.reply now normalize through the shared normalize_message helper. Lambda uses the same helper.
- U+200C and U+200D are preserved in model-bound text; U+200B becomes a word boundary; U+FEFF is removed.
- safety_match_text builds a separate matching-only view that ignores invisible format controls for deterministic safety pattern matching. Original normalized text remains intact for model context.
- This does not establish multilingual safety support. The matching view remains English-pattern-oriented and may alter evidence spans.

### Updated verification
- Python unit suite: 209/209 passed.
- Mobile TypeScript typecheck: passed.
- Browser JavaScript syntax check: passed.
- Python compileall: passed.
- Development/held-out integrity: 12 + 8 schema/overlap checks passed.
- Voice confirmation fixtures: 7 schema/consistency checks passed.
- Expo prebuild configuration resolution: passed; physical iOS build and device runtime test remain outstanding.
- No provider inference, real-user data, deployment or cloud resource changes were used.

### Remaining critical gates
- The mobile preview credential is still embedded in mobile source and must be removed/rotated before wider distribution.
- Browser speech recognition may use an external browser speech service. iOS is configured to require on-device recognition, but physical-device and installed-language tests remain outstanding.
- User confirmation reduces ASR mismatch risk but does not prove recognition accuracy.
- Provider policy parity remains unresolved and must not be changed until a qualified mental-health/crisis reviewer approves a provider-neutral policy contract.
- Human blinded scoring and independent clinical/safety review remain outstanding. Passing engineering tests do not establish clinical safety or production readiness.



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



## 2026-12-04 handoff migration and updated evidence status

### Main workspace boundary
Downloads is the authoritative main project. The Antigravity handoff project was treated as read-only. Its web UI and mobile UX files were copied into Downloads after backing up the previous main UI and local server. The handoff source folder was not written to. Main architecture, local-state index, cookie/origin checks, native project and Unicode-aware normalizer were preserved.

### UI and route integration
- Added `/api/chat`, `/api/chat-stream`, and `/api/mobile-chat-stream` routes to the Downloads local server. They use the existing guarded `Conversation.reply` pipeline and existing session boundaries. Mobile text and voice share one session.
- Mobile requests normalize before routing. Deterministic safety handoffs remain available while external model inference is disabled; ordinary inference remains opt-in.
- Current SSE adapters emit one final `done` event after generation. The interface supports the handoff event contract, but incremental provider token streaming has not been migrated.
- Browser speech recognition may process microphone audio through its configured recognition service. The UI discloses this. Mobile explicitly requires on-device recognition and fails closed when unavailable. Neither behavior has been physically device-tested in this migration.

### Safety changes adopted
- Added handoff's compositional secondary risk heuristic and targeted expansions for third-party intent, abuse, child-safety, historical disclosures and indirect self-harm signals.
- Preserved main's `safety_match_text` separation and model-text Unicode join-control preservation. Did not copy the handoff normalizer that deletes U+200C/U+200D.
- Did not adopt automatic reassessment/clearing of active `uncertain_risk` safety state. That semantic change remains behind qualified review.

### Evaluation assets and contamination disclosure
- Added 1,200 synthetic cases: 720 development, 240 validation and 240 originally designated held-out, across 12 categories. Added a blinded multi-reviewer evaluation engine and protocol drafts. The 36-case evaluation-engine run used synthetic placeholder responses and is a structural dry-run, not human scoring.
- The original v1 held-out split was inspected and used to guide safety-rule changes on 2026-12-04. It is therefore exposed and no longer qualifies as independent holdout evidence. The benchmark runner excludes it by default; see `datasets/solaceo_v1/README.md`. A fresh independently authored holdout is required after candidate freeze.
- After additive rule changes, the synthetic v1 runner reported 0 English critical misses and 0 false positives across dev, validation and the exposed former holdout. It reported 0/90 matches for non-English probes. These results are limited to a synthetic template-generated fixture bank and must not be presented as real-world sensitivity, clinical validation or multilingual support.

### Verification after migration
- Python unit suite: 223/223 passed.
- Python compileall: passed.
- Browser JavaScript syntax check: passed.
- Mobile TypeScript typecheck: passed.
- Evaluation engine structural dry-run: 36 synthetic placeholder pairs validated.
- No live provider inference, real-user data, human scoring, cloud deployment or external release occurred.

### Remaining gates
1. Independently author and lock a new holdout after freezing the current rules and prompts.
2. Obtain qualified native-language review and build real multilingual routing/ASR evaluation; the current synthetic non-English probes all miss.
3. Obtain qualified safety, clinical and privacy review of the policy contract before prompt harmonization or safety-state semantic changes.
4. Run at least two independent blinded human reviewers per case with qualified adjudication for critical cases; the current engine dry-run is not human evidence.
5. Implement real incremental streaming only with provider-level output checks that prevent unsafe partial text from being delivered.
6. Complete native physical-device voice tests and continue to restrict this research prototype from public mental-health use.
