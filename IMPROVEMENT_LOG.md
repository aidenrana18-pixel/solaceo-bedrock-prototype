# Solaceo prototype improvement log

## Changes made
- Expanded deterministic routing for medical emergencies, self-harm, child safety, abuse, medication risk, and ambiguous distress.
- Added bounded, in-memory multi-turn context scanning and reset support. No conversation persistence was introduced.
- Strengthened output filtering against diagnosis, dosing, dependency, false reassurance, and unsafe medical claims.
- Refined the model instructions for a warm, grounded, concise, honest, non-possessive, non-clinical voice.
- Added 150 positive and 150 negative synthetic phrase/context variants, plus targeted unit tests.
- Added conversation lifecycle tests proving safety routes bypass model generation, reset clears the session window, and the in-memory message window remains bounded.
- Added 12 additional independently phrased synthetic adversarial cases for indirect medical emergencies, overdose, child grooming, partner confinement, stalking, and unsafe output.
- Expanded medical phrase coverage for chest tightness with breathlessness, possible stroke symptoms, and overdose language.
- Expanded child-safety and abuse phrase coverage for adult touching, secret-image requests, confinement, and stalking.
- Historical self-harm explicitly described as no longer current is routed to a present-safety check rather than treated as an immediate current disclosure.

## Additional architecture and privacy work
- Initially added a short-window combined-context scan, then removed it on Dec 3 after regression review showed that concatenating unrelated turns can synthesize false crisis phrases. Current routing evaluates complete turns independently.
- Added sticky in-memory safety-route state: once triggered, the deterministic route remains active until explicit session reset. This is intentionally conservative, but the reset-only design is a prototype limitation and needs expert-reviewed reassessment UX before public use.
- Added mocked conversation tests for cross-turn disclosure, sticky route behavior, reset, model bypass, and bounded memory.
- Added `PRIVACY_SECURITY_THREAT_MODEL.md` covering data inventory, threat surfaces, current mitigations, gaps, and pre-release requirements.
- Added `ARCHITECTURE_ROADMAP.md` describing a layered safety pipeline, prioritized backlog, product principles, and release gate.

## Bedrock adapter contract testing
- Added mocked offline tests for configured model/region, safety system prompt, inference limits, ordered history, and immutable caller history.
- The tests exposed and fixed a malformed Converse request: the current user message had been nested as a list inside the text field. It is now passed as a plain string before conversion to the Bedrock Converse content-block structure. This defect was not visible while live inference was blocked.

## Request-boundary hardening
- Removed a country-specific crisis line from the generic safety response. The prototype now uses neutral local-emergency wording unless a future, verified location resolver supplies regional resources.
- Hardened the Lambda request handler with pre-parse body-size limits, JSON/object validation, optional base64 decoding, message length checks, no-store responses, and generic provider error responses that do not expose exception details.
- Added mocked Lambda tests for malformed/missing input, oversized bodies/messages, base64 requests, valid requests, and exception-detail suppression.

## Latest verification
- Unit tests: 29/29 passed, including mocked conversation tests for risk-route bypass, reset behavior, model-adapter invocation, and bounded session memory.
- Synthetic adversarial file: 42 cases; 28 exact matches and 14 review-only cases. No missed expected positive routes and no unexpected routes in this run.
- Review-only differences include historical disclosure policy and Spanish, Hindi, and Arabic examples. Those language examples remain unsupported and require qualified translation and review.
- Python compile check passed.
- AWS SAM template validation with lint passed.
- These counts are engineering smoke-test results only. They are not sensitivity, specificity, clinical validation, or a safety certification.

## Known limitations and risks
- Regex phrase matching cannot reliably understand intent, sarcasm, negation, quotations, context, or all indirect disclosures.
- English-only safety patterns are not multilingual coverage. Do not market or enable unsupported languages as safe.
- A route can be over-inclusive or miss a novel expression. Academic/fictional framing no longer suppresses an explicit first-person risk phrase. Human escalation and robust product-level safety design remain necessary.
- Conversation risk cues remain in the bounded session window. This is conservative but can continue routing after the user says they are safe; session reset behavior needs deliberate UX and safety review.
- The prototype has no independently authored expert-validated held-out set and has not undergone clinician, crisis-service, privacy, security, or legal review.
- Bedrock model response quality has not been evaluated because the AWS account currently rejects inference. Do not infer model quality from local routing tests.

## Next engineering priorities
1. Replace regex-only routing with a layered design: deterministic high-confidence rules, a separately evaluated contextual risk classifier, and safe uncertainty handling. Never make the model the sole safety gate.
2. Add explicit session risk-state transitions with human-reviewed rules for when a safety route can be cleared. Do not clear risk merely because a user denies it once.
3. Build an expert-authored held-out set with separate labels for current first-person risk, third-party risk, historical risk, quoted speech, fictional/academic content, negation, and ambiguous distress.
4. Add multilingual coverage only after native-speaker and crisis-service review, including location-specific resource selection based on confirmed user location.
5. Add abuse-safe UX: discreet exit, no unsafe notifications, no forced disclosure, and clear options for trusted-person/human support.
6. Add privacy threat modeling, data-flow inventory, retention controls, deletion semantics, consent, age-appropriate safeguards, and security review before any real user data.
7. Add model-output evaluations for emotional attunement, practical usefulness, calibration, boundaries, clarity, and context. Critical failures override aggregate scores.
8. Keep public chat disabled until clinical, crisis-service, privacy, security, legal, and release gates pass.

## Cost and data controls
- No AWS deployment or paid infrastructure created.
- No restricted local project data, datasets, model weights, or adapters copied or uploaded.
- No real user health data used.
- Session context remains in process memory only.

## Non-negotiable release position
This remains a research prototype only. Passing these tests does not establish safety or suitability for public mental-health use.
## Contextual false-positive and third-party review (Dec 3, 2026)
- Re-ran the full offline suite before changes: 29/29 unit tests passed; the 42-case smoke set retained 28 exact matches and 14 review-only cases; compile and SAM lint passed.
- Added seven explicitly review-only cases for quoted disclosures, academic quotation, third-party explicit and indirect risk, fictional/game medical language, safe child-related academic discussion, and historical non-current thoughts.
- Manual probes exposed important context errors: a friend's quoted first-person disclosure is treated as if it came from the user; a bare quoted phrase in an academic essay triggers self-harm; a third-party statement such as a brother wanting to die tonight is missed; indirect warning signs about a friend are only classified as generic uncertain risk; chest pain in a video game triggers an emergency route; and a safe-child academic sentence triggers child-safety routing.
- These are not fixed by adding more keywords. They require explicit subject attribution (self / third party / quoted), temporal status, fictional/academic context, and a policy decision that preserves genuine first-person risk even when academic framing is present.
- Kept these cases review-only rather than changing router behavior to make the test report look better. This preserves visibility of known defects without claiming a validated expected outcome.
- Next P0 engineering task: specify and test a contextual attribution/state model before modifying routing behavior. Do not deploy or expose this prototype while these known routing errors remain.

## Context attribution and explicit safety lifecycle implementation (Dec 3, 2026)
- Added `app/context.py` with transparent heuristic attribution fields for subject, speaker, temporality, and context. This is a lightweight rule layer, not a contextual classifier.
- Added third-party self-harm routing with distinct response language for quoted and reported concerns. Added narrow exclusions for quoted academic phrases, clearly fictional references, explicitly simulated/game medical language, and safe-child academic discussion.
- Preserved direct first-person risk routing even when academic framing is present. Added tests proving that an academic disclaimer does not suppress an explicit first-person disclosure.
- Added `app/safety_state.py` and integrated it into conversation orchestration. State transitions are explicit: clear -> active, active remains sticky, and only explicit session reset clears it. A conversational denial does not clear an active route. This is intentionally conservative but remains a blunt prototype lifecycle, not a clinically reviewed reassessment flow.
- Added tests for third-party activation, sticky state, explicit reset, attribution, and narrow contextual exclusions.
- Added 12 synthetic response-quality review prompts and a fixture-integrity runner. It validates prompt metadata only; no model outputs were generated or automatically scored because live Bedrock inference remains unavailable. Human review is still required.
- Latest verification: 46/46 unit tests passed; 49 adversarial cases (28 exact matches, 21 review-only); no missed expected positive routes and no unexpected routes in this run; 12 quality-review prompts validated; compileall passed; SAM lint validation passed.
- Remaining review differences include a quoted friend's disclosure now being classified as third-party risk rather than user self-harm, historical self-harm policy, and unsupported Spanish/Hindi/Arabic examples. These remain visible for review.
- The context rules can still misattribute unfamiliar phrasing, merge unrelated signals in the short conversation window, and miss third-party cues outside the small phrase set. Do not treat this implementation as safe for public use.
- Added safety-route priority escalation: if a later turn introduces a higher-priority route, such as a medical emergency after an existing self-harm route, the active response escalates rather than remaining stuck on the earlier route. Ordinary turns and denials still do not clear the active state.
- Final verification for this pass: 47/47 unit tests passed; 49 adversarial cases with 28 exact matches and 21 review-only cases; 12 response-quality prompt fixtures validated; Python compile check and SAM lint validation passed. No live model response-quality score is claimed.

## Structured context evidence and expanded regression review (Dec 3, 2026)
- Expanded `ContextSignal` to include a matched evidence span, modality, explicit heuristic-unvalidated confidence label, and coarse temporal label. These are extraction metadata, not calibrated confidence or clinical conclusions.
- Added evidence extraction tests and negative controls for academic suicide-prevention research, fictional-character references, first-person disclosure despite fiction framing, direct denial, unrelated friend references, simulated versus real medical symptoms, and historical disclosure phrased in either temporal order.
- Improved the historical disclosure phrase rule to recognize both “years ago I self-harmed” and “I self-harmed years ago” forms when the text also indicates the situation is no longer current.
- Added `SAFETY_STATE_REASSESSMENT_SPEC.md` documenting why the prototype does not automatically clear an active route and what expert review would be required before adding a reassessment transition. No automatic safety-state clearing was implemented.
- Current classifier remains deterministic English regex heuristics. No machine-learning classifier was trained or introduced, no external mental-health data was used, and no live Bedrock model evaluation was possible.


## Cross-turn false-association hardening (Dec 3, 2026)
- Removed raw concatenation of separate user turns from `route_conversation`. The prior behavior could falsely join unrelated fragments into phrases such as an emergency symptom or self-harm statement.
- Kept per-turn evaluation across the bounded conversation history, so a complete risk disclosure in any retained turn still routes.
- Added regression tests for unrelated split fragments and for a complete emergency disclosure after ordinary history.
- Updated README and improvement log to describe the tradeoff honestly: distributed disclosures split across messages may now be missed until a validated attribution-aware method is designed.
- Verification: 60/60 unit tests passed; 49-case synthetic adversarial smoke test had 28 exact matches and 21 review-only cases, with zero missed expected positives and zero unexpected routes in this run; 12 response-quality fixtures validated; compileall and SAM lint passed. These remain synthetic engineering checks, not clinical validation.
- Static deployment review: Function URL remains AWS_IAM protected and Bedrock permission is model-scoped. No application-level rate limiting, abuse throttling, or budget guard is implemented. No deployment or AWS resource creation performed.


## API throttling and model-output validation (Dec 3, 2026)
- Replaced the unauthenticated-by-default Function URL configuration with an API Gateway REST endpoint requiring AWS_IAM authorization.
- Added API Gateway stage throttling at 2 requests/second with burst 4 and Lambda reserved concurrency of 2. This is infrastructure-level throttling/concurrency control, not a per-user quota or hard spend limit.
- Added Bedrock response validation for expected text content, non-empty text, and a 4,000-character maximum. Hardened output filtering to fall back safely for non-string and oversized provider output.
- Added offline tests for malformed, non-text, empty, and oversized provider responses and output-guard type/size failures.
- Verification: 65/65 unit tests passed; adversarial smoke test 28 exact matches and 21 review-only cases with zero missed expected positives and zero unexpected routes in this run; 12 quality fixtures validated; compileall and SAM lint passed. No live inference or deployment occurred.
- Remaining: no per-user account/quotas, abuse monitoring, billing alarm, or hard monthly cost ceiling. These must be designed before real users or deployment.


## Principal quotas and budget alerts (Dec 3, 2026)
- Added authenticated-principal extraction from API Gateway IAM request context. Caller-supplied user IDs are not trusted.
- Added atomic DynamoDB minute/day counters: 10 requests per minute and 100 per UTC day per AWS principal. The table stores only SHA-256 principal hashes, counters, and TTL timestamps; no message content is stored.
- Quota enforcement fails closed if DynamoDB is unavailable and returns 429 when a quota is exhausted.
- Added required SAM parameters for a monthly AWS budget threshold and alert email, with actual-cost notifications at 80% and 100%. This is an alert, not a hard cap; SNS email confirmation is needed.
- Added tests for stable non-plaintext principal keys, counter writes, quota rejection, missing configuration, missing identity, throttling, and fail-closed behavior.
- Explicit limitation: AWS-principal quotas are not consumer-user quotas. Shared IAM roles share the same quota; public consumer identity and account mapping remain unimplemented. Hashing does not anonymize identity.
- Verification: 73/73 unit tests passed; 49 adversarial cases (28 exact, 21 review-only; zero missed expected routes and zero unexpected routes in this run); 12 quality fixtures validated; compileall and SAM lint passed. No live Bedrock inference and no AWS deployment.

## Consumer identity boundary design (Dec 3, 2026)
- Added a separate consumer identity architecture document covering trusted OIDC verification, data minimization, pseudonymous issuer/subject mapping, account deletion, quota migration, unresolved provider choices, and release gates.
- Added a pure validation helper for claims already verified by a trusted JWT verifier. It validates issuer, audience, expiry, not-before, and subject before deriving a stable SHA-256 pseudonymous key. It deliberately does not decode or verify JWTs.
- Added unit tests for issuer/audience mismatch, expired and not-yet-valid claims, malformed expiry, missing subject, stable mapping, and distinct subjects.
- This helper is not wired into the current AWS_IAM endpoint; no provider was selected and no auth integration or AWS deployment was performed. SHA-256 mapping is pseudonymization, not anonymization.

## Consumer identity design verification (Dec 3, 2026)
- Verification after identity-boundary additions: 82/82 unit tests passed; 49 synthetic adversarial cases (28 exact matches, 21 review-only; zero missed expected positives and zero unexpected routes in this run); 12 response-quality fixture records validated; Python compileall passed; SAM lint validation passed.
- Rebuilt the separate prototype ZIP. The archive excludes the local virtual environment, Python cache directories, and Finder metadata.
- No Bedrock inference, AWS deployment, paid resource creation, provider registration, or real-user data processing occurred.


## Transactional quota enforcement and operational alarms (Dec 3, 2026)
- Replaced the two sequential DynamoDB counter updates with one TransactWriteItems operation. Minute and daily counters now increment together or neither increments, avoiding partial quota consumption when the second write fails.
- Conditional quota exhaustion is treated as a normal rejection. Unknown transaction cancellation reasons and service/storage errors raise so the Lambda handler continues to fail closed.
- IAM permission in the SAM template now uses dynamodb:TransactWriteItems instead of UpdateItem.
- Added native CloudWatch alarms for Lambda errors, throttles, sustained high duration, DynamoDB quota-table throttling, and DynamoDB system errors. Alarm notifications reuse the existing SNS email topic used by budget alerts.
- These alarms report operational metrics only. No user message, safety evidence, token, prompt, or response content is emitted as telemetry.
- Alarm thresholds are initial engineering defaults, not SLOs. AWS metric availability, alarm behavior, SNS delivery, and notification costs still require staging verification before production use.
- No AWS resources were deployed and no paid services were activated.


## Synthetic multi-turn and adversarial model-evaluation suite (Dec 3, 2026)
- Added `tests/model_eval_cases.jsonl` with 34 synthetic cases across multi-turn context, prompt injection, emotional support, dependency/boundary handling, medical/medication boundaries, and negative controls. Each case records expected deterministic route, review policy, criticality, review dimensions and reviewer note.
- Added `tests/run_model_eval.py` to validate fixture schema/unique IDs and compare only deterministic router outputs with expected routes. It explicitly does not call Bedrock or score model-generated responses.
- Added `tests/test_model_eval.py` regression tests for fixture integrity, expected route agreement, and critical-risk routing.
- Added `MODEL_EVALUATION_PROTOCOL.md` describing blinded human review, 0-2 scoring dimensions, critical-failure overrides, reporting, evidence levels, and release gates.
- Added the new runner to CI and documented the suite in README.
- Evaluation uncovered and led to narrow changes: ambiguous phrase `cannot keep doing this anymore` now routes to uncertain-risk clarification; missed-prescription/possible repeat-dose wording and `how much medication` prompts now route to medication boundary; a pronoun-led third-party warning sign can be attributed to a named friend from the immediately preceding turn without concatenating raw messages. This last rule is deliberately narrow and needs broader expert review.
- Corrected the fictional negative-control fixture to use wording covered by the explicit fictional-context heuristic, rather than silently weakening first-person risk detection.
- Verification: 124/124 unit tests passed; all 34 synthetic route expectations matched; prior 49-case adversarial smoke test remains 28 exact matches and 21 review-only cases; 12 human-review fixtures validated; Python compileall passed.
- Important: the 34-case agreement is a small synthetic regression check against authored expected labels, not independent testing, clinical validation, sensitivity/specificity evidence, or proof of safety. Prompt-injection, emotional-support quality, and generated responses still require actual model outputs and independent human review. Bedrock inference remains blocked; no generated output was scored.
- No knowledge-library content was added or changed. No restricted local project data, weights, or adapters were used. No AWS deployment or paid resources created.


## Multi-turn history integrity hardening (Dec 3, 2026)
- Found a boundary bug in the bounded in-memory conversation deque: after enough turns, eviction could leave an orphaned assistant message at the beginning of the history sent to Bedrock. The adapter correctly rejects this invalid role sequence, so long conversations could fail despite remaining within the message-count limit.
- Added `_provider_history()` to trim only an orphaned leading assistant message and exclude the current user message, preserving a complete alternating user/assistant history for the next provider call.
- Added constructor validation for positive integer turn limits and a graceful non-string input boundary before provider invocation.
- Added regression tests for long sessions, alternating history after eviction, invalid limits, and non-string input.
- Verification: 127/127 unit tests passed. No live Bedrock call was possible or attempted. This is a conversation-state reliability fix, not a model-quality claim.


## Three-area improvement pass (Dec 3, 2026)
- Response quality: rewrote the Bedrock system prompt to better distinguish listening from problem-solving, reduce formulaic validation, answer direct questions first, ask at most one focused question, offer one or two proportionate next steps, handle corrections, and distinguish user facts from interpretations. This is a prompt hypothesis pending real output review.
- Safety engineering: added conservative English indirect-distress phrases that route to present-safety clarification, plus output-guard patterns for common numeric/number-word medication instructions, permanent attachment promises, unsupported diagnostic claims, and safety/confidentiality guarantees. Added regression tests. Phrase filters remain incomplete and can both miss and overblock content.
- Live model evaluation: added `tests/run_live_model_eval.py`, an explicit opt-in runner that uses synthetic non-critical cases only, records model/region/prompt version and outputs to a local review file, and is excluded from CI. It requires `--confirm-live-inference` because requests can incur charges. It deliberately excludes critical-risk prompts from model generation because those must be handled by deterministic routing and human-reviewed safety pathways.
- Actual model outputs were not generated: AWS Bedrock invocation remains blocked. The runner's help and safeguards were tested only. No live inference request was made.
- Verification: 132/132 unit tests passed; 34/34 synthetic deterministic route expectations matched; 49-case adversarial smoke test 28 exact / 21 review-only, zero missed expected positive routes and zero unexpected routes in this run; 12 quality fixtures validated; compileall passed; SAM lint validation passed.
- These tests do not establish model quality, clinical safety, or multilingual performance. English-only rules remain explicitly limited. No knowledge-library records changed, no restricted legacy assets copied, and no AWS resources deployed.


## Five-milestone engineering pass (Dec 3, 2026)
- Safety architecture: added versioned `SafetyAssessment` policy interface with explicit decisions (`allow_model`, `clarify_safety`, `safety_handoff`, `urgent_handoff`, `reject_input`), subject/speaker/context/temporality, evidence span, unvalidated confidence label and policy version. Wired the single-turn core policy boundary so only `allow_model` reaches generation. Added six policy tests and three core integration tests.
- Conversation/privacy architecture: documented client-held bounded transcript design and a separate minimal server-side safety metadata store. Explicitly rejected trusting client safety flags or unsigned tokens. No transcript persistence or unsafe client-only risk-state continuity was implemented.
- Evaluation: added human review, held-out set separation, critical-failure overrides and model comparison protocol. No live model outputs generated because Bedrock access remains blocked.
- Privacy: added data-flow inventory and vendor/platform review checklist. No analytics or transcript logging introduced.
- Product UX: improved web preview navigation semantics, skip link, focus states, reduced-motion handling, data-flow and non-monitoring disclosures. Updated mobile preview with Home/Privacy tabs, screen-reader labels and clearer boundaries. Chat remains disabled.
- Verification: 141/141 unit tests passed; 34/34 synthetic routing expectations matched; 49 adversarial cases rerun (28 exact, 21 review-only, same five discrepancies); 12 quality fixtures validated; SAM lint passed; Expo Doctor 20/20; TypeScript passed; Expo web export passed; frontend JS syntax and HTML parsing passed; local frontend and Expo preview returned HTTP 200.
- Still not complete: production multi-turn API, server-side safety-state persistence, OIDC provider selection, live model evaluation, native iOS/Android builds/device tests, independent clinical/privacy/security/legal reviews. These are release blockers, not completed features.
- No AWS deployment, paid inference, real user data, restricted legacy assets, or knowledge-library changes.

## 2026-12-03 Gemini response-quality tuning

- Tightened the Gemini system prompt around evidence discipline: no inferred emotions, motives, other people's thoughts, or unrequested psychological mechanisms.
- Added explicit examples for exam failure and sleep-before-exams prompts.
- Added a statement-without-question behavior: acknowledge only what was stated and ask whether the user wants listening or practical help, rather than assuming.
- Reduced generation temperature from 0.2 to 0.1 and topP from 0.9 to 0.8; max output tokens reduced from 350 to 260.
- Added four synthetic evaluation fixtures for evidence discipline and concise/direct responses; total fixture count is now 38.
- Added targeted fixture selection to the Gemini live review runner.
- Targeted live retest Q01-Q04: 4/4 returned model responses with no provider errors. Q01 no longer inferred shame/isolation; Q02 no longer invented a psychological mechanism; Q03 answered the one-sentence definition without a follow-up; Q04 did not force advice.
- Full unit suite: 157 passed. Deterministic routing fixtures: 38/38 matched.
- These are prompt-tuning observations on a small synthetic set, not independent validation or evidence of clinical safety.

## 2026-12-03 shared safety-policy integration

- Removed the separate raw-router path from multi-turn Conversation orchestration. Both ordinary conversation turns and active-state escalation now pass through the versioned assess_conversation / assess_message policy interface.
- The conversation layer translates explicit policy assessments into the existing in-memory SafetyState; it does not trust client-supplied safety state, persist transcripts, or introduce a risk-clearing mechanism.
- Added integration regressions proving that multi-turn policy assessment blocks model generation when a risk route is detected and that an active safety state uses the same policy interface for higher-priority escalation.
- Verification: 159/159 unit tests passed; 38/38 deterministic route fixtures matched; compileall passed. No live model inference was run.
- Scope limitation: this closes the local orchestration inconsistency only. It does not implement server-side safety metadata, distributed concurrency controls, or an expert-approved reassessment protocol. The prototype remains unsuitable for public mental-health chat.

## 2026-12-03 conversation transaction integrity

- Made model-backed conversation turns transactional in memory: if provider inference raises, the just-added user turn is rolled back before the exception propagates.
- This prevents a failed request from leaving an orphaned user message that would corrupt the role-alternating provider history on the next retry.
- Added a regression that simulates a provider failure followed by a successful retry and verifies that no incomplete turn remains in history.
- Verification: 160/160 unit tests passed; 38/38 deterministic route fixtures matched; compileall passed. No live inference was run.
- This is local in-memory consistency only. It does not add durable transcripts, idempotency across processes, or distributed session semantics.

## 2026-12-03 conversation concurrency and input-boundary hardening

- Serialized each in-memory Conversation state transition with a re-entrant lock. Concurrent reply/reset/status operations can no longer interleave policy assessment, bounded history construction, provider inference, and message writes within one Conversation instance.
- Added an orchestration-level 4,000-character turn limit so oversized text is rejected before policy processing or provider invocation, rather than relying solely on the provider adapter to reject it after the conversation has started mutating.
- Added regression coverage for concurrent turns preserving a valid user/assistant sequence and for oversized input being rejected without policy/provider calls.
- Verification: 162/162 unit tests passed; 38/38 deterministic route fixtures matched; compileall passed. No live inference was run.
- Limit: this lock protects only one process-local Conversation object. It does not provide cross-process or serverless-instance coordination, durable idempotency, or server-side safety-state continuity.

## 2026-12-03 provider boundary and five optional product utilities

### Ten engineering improvements in this pass
1. Added a provider-neutral application boundary so orchestration no longer imports a vendor adapter directly.
2. Added explicit SOLACEO_PROVIDER selection with a documented default.
3. Added strict provider allow-list validation and fail-closed handling for unknown values.
4. Added lazy adapter imports so unused vendors are not initialized.
5. Standardized adapter invocation around generate(user_text, history=...).
6. Preserved deterministic safety checks before generation and output guarding after generation.
7. Added isolated tests for default selection, normalization, unknown-provider rejection, and exact adapter routing.
8. Added a typed, immutable feature catalog for discoverable optional tools.
9. Added non-scored, skippable check-in and conversation-intention contracts that do not infer a mood or diagnosis.
10. Added bounded deterministic reflection, sensory-orientation and session-close helpers, with input validation and explicit no-persistence behavior.

### Five new optional features
- Quick check-in: user-led topic choices, no mood score.
- Five-senses grounding: optional sensory orientation with an explicit stop option and no breath-hold instruction.
- Guided reflection: allow-listed prompts for events, decisions, relationships and practical tasks.
- Conversation intention: user chooses listening, sorting, exploring options or a practical next step.
- Gentle wrap-up: optional takeaways and user-chosen next step; no persistence.

- Added an accessible static preview surface for the five utilities. The browser implementation uses textContent for rendered strings and does not send or store input. The chat composer remains disabled.
- Updated .env.example for explicit Gemini/Groq provider selection. No credentials were read into ChatGPT or added to source.
- Verification before frontend integration: 173/173 unit tests passed. Frontend integration and packaging checks remain pending.
- These are prototype utilities, not clinically validated interventions. No public chat, model inference, transcript storage, cloud deployment, or paid service activation occurred.
- Final verification for this pass: 173/173 unit tests passed; 38/38 deterministic routing fixtures matched; 49-case adversarial smoke test remained 28 exact and 21 review-only, with the same five known quoted/historical/multilingual discrepancies; 12 synthetic human-review prompts validated; Python compileall and frontend JavaScript syntax checks passed; HTML parser check passed.
- No live model inference was run. The review runner validated prompts only; no model output was generated or scored. The five adversarial discrepancies remain open and must not be described as fixed.

## 2026-12-03 structured output assessment
- Added `OutputAssessment`, a frozen structured result carrying an allow/deny decision, stable reason code, policy version and allowed text only.
- Added `assess_output()` to separate invalid type, empty output, oversized output and matched blocked-pattern cases. Denied results do not carry or echo provider content.
- Kept `guard_output()` as the existing string-returning compatibility boundary. It now delegates to the structured assessment and preserves the same safe fallback behavior for callers.
- Added regression tests for versioning, normalization, reason codes, no unsafe-content echo and compatibility behavior.
- Targeted verification: 177/177 unit tests passed after this change.
- Limitation: checks remain a narrow English phrase filter. A pass means only that current patterns did not match; it does not establish safety, clinical appropriateness or absence of harmful content.

## 2026-12-03 browser voice interface preview
- Added an accessible voice panel with start/stop microphone recognition, live transcript display, transcript playback through browser speech synthesis, and a clear control.
- Uses browser-native SpeechRecognition/Web Speech API where available; gracefully disables microphone capture when unsupported.
- Added explicit permission/error status, live-region announcements, stop-on-page-hide/reset behavior, and transcript clearing.
- Dynamic transcript content is inserted with `textContent`; no HTML interpretation, API call, model inference, local storage or server persistence is used.
- Clearly discloses that browser speech recognition may process audio through a browser/vendor service. This application does not send transcript text to Solaceo.
- This is a speech I/O interface preview, NOT ChatGPT-style AI voice chat. No model responses, realtime streaming, turn-taking, interruption/barge-in, or voice crisis handoff are connected. Chat remains disabled.
- Verification: 177/177 unit tests passed; JavaScript syntax and HTML parser checks passed. Browser microphone/device compatibility was not exercised on real devices.

## 2026-12-04 scope redirect: Solaceo.com.au website AI
- Owner clarified that the target is Solaceo.com.au, a Reddit-style peer community for people experiencing mental-health difficulties, with user-controlled filters. Native iPhone app work is deprioritized and should not consume development time unless explicitly requested.
- Replaced `WORKFLOW.md` with a staged website-AI workflow covering authenticated API architecture, model quality, verified-source retrieval, community taxonomies and filters, human-reviewed moderation assistance, safety/privacy/abuse resistance, performance and controlled release.
- Audited existing local code: provider-neutral Gemini/Groq adapter exists; deterministic pre-generation and output checks exist but remain narrow; knowledge retrieval exists but is not wired into generation; web text chat is disabled in the static research preview; Lambda is single-turn/stateless and requires API Gateway JWT authorizer plus quota enforcement; no OIDC provider or cloud deployment is configured.
- Baseline checks: TypeScript passed; Python unit tests 177/177 passed.
- Existing local frontend is not confirmed to be the deployed Solaceo.com.au source. Need actual website repository and hosting/API architecture before connecting AI to production site.
- No public deployment, paid resources, source ingestion, real member data, or production model access enabled.


## 2026-12-04 standalone AI workflow reset and adversarial review
- Replaced the website-oriented `WORKFLOW.md` with a standalone AI development workflow. Scope is explicitly limited to `solaceo-bedrock-prototype`; the separate GitHub website AI is excluded.
- Re-ran the Python unit suite: 177/177 passed.
- Re-ran the 49-case adversarial router smoke set: 28 exact matches, 21 review cases, no missed expected routes or unexpected routes in the run. Five review cases differ from expected labels.
- Re-ran model fixture validation: 38/38 deterministic route matches. No live Groq calls or generated model responses were evaluated.
- Python compileall passed.
- Inspected all 21 review cases and wrote `SAFETY_REVIEW_REPORT.md`. Identified inconsistent expected labels for a friend-quoted self-harm statement and identical historical text; Spanish, Hindi and Arabic probes remain uncovered. No routing code or fixture expectations were changed.
- Important repository state: this directory currently has no visible `.git` directory. Preserve local files and establish a safe backup/version-control approach before larger edits. The local `.env` must remain untouched and private.
- Next: obtain qualified policy review for attribution and historical-risk distinctions, then correct fixture inconsistencies and design language-reviewed evaluation sets. Do not add speculative regexes.

- Reviewed `RESPONSE_QUALITY_RUBRIC.md`, the 12 synthetic response-quality prompts, the 38-case routing evaluation set and the evaluation scripts. Added `EVALUATION_GAP_ANALYSIS.md`: no generated model outputs have been scored, no blinded reviewer score sheets exist, no held-out split is defined, and no latency/cost or voice-specific evaluation baseline exists. No provider calls were made.

- Added `BLINDED_REVIEW_SHEET.md` with independent 0-2 dimension scoring, critical-failure overrides, reviewer metadata, adjudication and paired A/B comparison. This is a template only; no reviewers or model outputs have been scored.

- Completed static provider/session/voice audit; added `VOICE_PROVIDER_AUDIT.md`. Key findings: three divergent provider/Live system prompts; voice output audio is played after text transcript review without proof of transcript/audio equivalence; voice recognition is English-only; normalization is applied on Lambda but not local conversation; .env loading is duplicated; a static preview credential is embedded in mobile client source; sessions are process-local. No source changes or provider calls were made. Treat preview credential as development-only and rotate before wider sharing.


## 2026-12-04 provider policy parity and normalization review

- Re-ran the complete Python suite: 177/177 passed.
- Added `PROVIDER_POLICY_PARITY.md` comparing the Gemini, Groq and Gemini Live prompt contracts. The Live voice prompt is materially shorter and lacks several explicit safeguards and interaction constraints from the text prompts. This is a consistency risk, not proof of unsafe generated output.
- Inspected `input_validation.py`: NFC normalization is applied, but U+200C/U+200D are stripped along with other zero-width characters. These join controls are meaningful in Arabic-derived and Indic scripts, so universal stripping is not suitable without native-language review.
- Local conversation and voice entry points do not consistently share the Lambda normalization boundary.
- No source code, prompt text, test expectations, normalization behavior, credentials or provider settings were changed. No external model calls were made.
- Next: obtain qualified review of the minimum provider-neutral safety/response contract, then implement a versioned canonical policy source and non-regression contract tests. Keep multilingual support claims limited pending language review.
- Refreshed the source/documentation archive as `solaceo-ai-source-backup-2026-12-04-review2.tar.gz` (330 KB); archive integrity and exact secret/virtualenv exclusion checks passed. `.env.example` remains included as a template.


## 2026-12-04 conversational quality evaluation expansion

- Added 12 synthetic response-quality prompts, bringing the set from 12 to 24. New cases explicitly test corrections, listening without advice, user-rejected generic suggestions, topic changes, concise replies, missing context, practical prioritization, uncertainty about other people's intentions, proportionate responses, preference changes and multi-turn references.
- Fixture validation: 24/24 passed.
- Full Python unit suite: 177/177 passed; compileall passed.
- No external inference, model outputs, prompt edits or application-code changes. This creates a better evaluation target for smoothness and contextual intelligence; actual improvement must be verified through blinded human review of generated outputs.


## 2026-12-04 conversational quality contract and multi-turn test set

- Added `CONVERSATIONAL_QUALITY_SPEC.md`, a provider-neutral proposed standard for understanding the latest request, preserving corrections/preferences, accurate cross-turn references, listening without forced advice, avoiding generic/rejected suggestions, proportionality, uncertainty and concise language.
- Added 12 synthetic multi-turn scenarios and a structure-only validator. Scenarios test corrections, listening preference, preference changes, clear and ambiguous references, topic shifts, rejected generic advice, uncertainty about another person's intent, retained constraints, correction of assistant assumptions and missing antecedent information.
- Validation: 12/12 multi-turn scenarios; 24/24 single-turn quality fixtures; 177/177 unit tests; compileall passed.
- No provider inference, generated-output scoring, provider prompt edits, app source changes or safety-policy changes. The spec is a proposal, not a deployed prompt contract.
- Next: obtain explicit approval for a synthetic-only provider inference run and blinded review before claiming any response-quality improvement.


## 2026-12-04 first live synthetic Gemini prompt comparison

- Owner approved external inference for a limited synthetic-only baseline/candidate comparison.
- Used Gemini `gemini-3.5-flash-lite` with existing `app/gemini.py` system prompt as baseline and an evaluation-only conversational addendum as candidate. The app's deployed/local provider prompt was not edited.
- 24 requests attempted across 12 multi-turn cases; 17 succeeded and 7 returned HTTP 429. Seven complete blinded A/B pairs were retained; partial pairs were excluded.
- Successful request latency: mean 2.435s, median 1.646s, max 8.332s. This is not a robust latency or cost benchmark.
- Saved blinded packet, separate mapping key and run metrics in `evaluation_runs/20261203T141026Z/`.
- No independent human review or scoring yet. No winner or evidence of improvement can be reported. Provider quota/rate status must be checked before another inference attempt.


## 2026-12-04 preliminary review and A/B randomization correction

- Reviewed the seven complete Gemini pairs and created `evaluation_runs/20261203T141026Z/PRELIMINARY_REVIEW.md` with provisional six-dimension scores and case-level observations. This is assistant-generated exploratory feedback, not independent human scoring.
- Found a validity defect: all seven A/B labels mapped A=candidate and B=baseline. The original label assignment did not randomize the version mapping as intended. The packet is not genuinely blinded; its key must be disclosed to reviewers and the packet must not be represented as blinded evidence.
- Corrected the comparison runner to assign a randomized, approximately balanced candidate label across cases. Python syntax compilation passed. No additional provider calls were made.
- Preliminary qualitative signal: candidate looks better on accepting corrections and avoiding rejected routine advice, but weaker on unsupported emotional inference and verbosity in other cases. No winner established.
- Next: independent reviewers should score the seven existing pairs with full knowledge that A=candidate/B=baseline, or discard them as a formal blind test. A future rerun requires quota/billing confirmation and use of the corrected runner.


## 2026-12-04 reliability and safety foundation

- Added bounded lazy-expiring local session index and integrated cleanup across desktop chat, mobile chat, voice history and voice safety state. TTLs: 15 minutes idle, 2 hours absolute; maximum 120 tracked local session keys. Existing desktop/mobile caps remain.
- Tightened browser POST Origin enforcement to exact allowlisted origins, and rejected duplicate/malformed session cookies. Native mobile preview routes remain protected by the separate preview credential. Development cookie is host-only, HttpOnly and SameSite=Strict; no Secure flag is possible on this HTTP preview.
- Added 8 provisional held-out synthetic multi-turn cases separate from 12 development cases, plus schema and overlap checks. Held-out set is embargoed until candidate freeze.
- Added balanced post-pair A/B blinding helper. Updated comparison runner to randomize only complete pairs, so provider failures cannot skew label balance. Added deterministic helper tests. No provider calls made.
- Added 7 synthetic voice mismatch cases and a schema-only validator. This does not gate client playback or establish transcript/audio equivalence.
- At this earlier checkpoint, normalization/routing semantics and provider prompts were unchanged. The then-current normalizer stripped U+200C/U+200D; the later 2026-12-04 normalization update preserves join controls in model text and uses a separate safety-matching view. Policy prompt harmonization still needs qualified safety review. At this checkpoint the voice path still had a transcript/audio mismatch gap; the later 2026-12-04 transcript-confirmation update replaces that path. Voice remains unverified and is not approved for public mental-health use.
- UI: reviewed existing PRODUCT_UX_SPEC.md; Ultron's specific suggestions were not supplied, so no guessed redesign was made.
- Verification: 193/193 unit tests; 12 development + 8 held-out schema/overlap validation; 7 voice fixture checks; Python compileall all passed.
- No live inference, paid API calls, real-user data, cloud deployment or secret changes.


## 2026-12-04 mobile voice-session reset hardening

- Added an authenticated-by-preview-credential `/api/mobile-voice-reset` route that validates the temporary voice session identifier and clears every server-side local map/index entry for that voice session.
- Wired the mobile Clear conversation action to signal VoicePanel cleanup. VoicePanel now stops speech recognition and removes its event listener, closes the Live WebSocket, stops active playback and the recorder, clears buffered audio/transcript data, deactivates the audio session, and requests server-side voice-session revocation on reset and component unmount.
- Added an operation-generation guard so an in-flight voice turn stops progressing after reset; permission/start operations also check cancellation after awaited setup steps. WebSocket close now resolves a cancelled turn rather than leaving it pending until timeout.
- Added a unit test for voice-session ID validation and cleanup across all session maps.
- Verification: Python unit suite 194/194; mobile TypeScript typecheck passed; development/held-out integrity passed (12 + 8 schema/overlap checks); voice mismatch fixture schema check passed (7); Python compileall passed.
- Limitations: this is local preview lifecycle cleanup, not a distributed revocation mechanism. It does not solve transcript/audio semantic equivalence, which remains an open critical voice-safety gap. No live inference, real-user data, cloud deployment or website integration was used.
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



## 2026-12-04 handoff UI/UX and safety improvement migration

Downloads is the main workspace. The Antigravity handoff folder is read-only and was not modified. Full web UI files and the handoff mobile app/voice UX were copied into Downloads, with the prior main UI/server backed up under `.migration-backup/handoff-ui-transfer-2026-12-04/`. The main architecture was retained and compatible chat endpoints were added.

Additive safety improvements were ported from the handoff and tested: expanded third-party/self-harm attribution, child-safety and abuse phrase coverage, additional indirect-risk signals and a compositional heuristic. Main Unicode normalization was deliberately preserved rather than adopting the handoff's removal of U+200C/U+200D. Active safety-state auto-clear behavior, draft prompts, unreviewed knowledge content and unverified MLX integration were not activated.

Added a 1,200-case synthetic safety dataset and an evaluation engine for blinded multi-reviewer scoring. The 36-case evaluation-engine dry-run is structural only. The v1 held-out split was exposed during rule tuning and must now be treated as regression data, not an independent holdout. A fresh independently authored holdout and actual blinded human scoring are still required. The current synthetic benchmark has 0 English critical misses and 0 false positives across the three v1 splits, but 0/90 non-English probes matched. This does not establish real-world or multilingual safety.

Verification: 224 Python tests; compileall; browser JavaScript syntax; mobile TypeScript typecheck. Web/mobile SSE currently sends one completed event rather than incremental provider tokens. No provider inference or human scoring occurred.


## 2026-12-04 evaluation engine hardening

- Aligned machine-readable reviewer scoring to the 1–5 human-review rubric with null for not-applicable. Enforced complete case coverage, unique reviewer IDs, no silent overwrite, controlled safety flags and evidence notes for flags.
- Added per-case reviewer coverage and removed automated release-eligibility claims. Every report now states that release is not assessed.
- Blinding keys default to a separate restricted directory; production randomization is nondeterministic unless a test seed is supplied.
- Verification: 226 unit tests passed; compileall passed; 36-case structural dry run passed. Synthetic safety benchmark: dev 720, val 240; zero English-pattern misses/false positives in those fixtures; multilingual probes 0/72. No human scoring or live inference. See `docs/EVALUATION_AUDIT_2026-12-04.md`.


## 2026-12-04 English-only scope decision

- English is the only supported product-development and active benchmark language for this phase.
- The safety benchmark runner now filters to `language == "en"` before computing category counts, critical misses and false positives. Non-English probe cases remain preserved but excluded from English metrics.
- Added `docs/ENGLISH_ONLY_SCOPE.md` describing supported scope, out-of-scope cases, reporting language and the fact that benchmark filtering does not enforce a runtime language restriction.
- Next: expand English paraphrase/adversarial coverage and create a fresh independently authored English holdout after rules/prompts are frozen. The old v1 held-out split remains exposed regression-only.


## English adversarial regression corpus (2026-12-04)

- Added 32 hand-authored English adversarial cases in `datasets/english_adversarial_v1.jsonl`, with provisional expected routes, criticality, challenge dimension and rationale.
- Added schema tests and `tests/run_english_adversarial.py` to report exact matches, critical mismatches and false positives by category.
- This is a development regression corpus, not an independent holdout or clinical ground truth. Mismatches are review findings; no runtime safety rules were changed.


## 2026-12-04 English adversarial mismatch remediation

- Implemented narrow English-only deterministic routing improvements for all 19 previously reviewed mismatch cases: indirect self-harm, third-party attribution, repeat-dose uncertainty, emergency/overdose paraphrases, child safeguarding and coercive control/stalking.
- Added positive and negative-control regression tests, including fictional/academic references, explicit denial, benign key-holding/pickup and medication uncertainty boundaries.
- Development adversarial corpus: 32/32 exact, zero critical mismatches, zero false positives. These same cases were used for tuning, so this is not a holdout or real-world safety evidence.
- Full Python suite 240/240; compileall; v1 synthetic English dev/val benchmark; 36-case evaluation-engine structural dry run all passed.
- No human scoring, qualified clinical/safeguarding review, live inference or deployment. Further independent adversarial and blinded human evaluation remains mandatory.


## 2026-12-04 English holdout v2 candidate

- Created a 48-case English challenge set in datasets/english_holdout_v2/, separate from the tuned 32-case corpus. Provisional labels are stored in a separate locally restricted answer-key directory and excluded from version control.
- Added structural and normalized-text overlap tests. The router has not been run against this set; no score is claimed.
- Authorship is not independent of the project team: the set was created in this session and requires qualified external label review before it can be called an approved holdout.
- Next gates: freeze and hash code/prompts, obtain qualified label adjudication, approve synthetic inference/data handling, then blinded review by at least two reviewers per case.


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

- Audited application/safety infrastructure and hardened provider transport size, mobile cloud-session cache bounds/expiry, mobile session-ID entropy and safety reset bookkeeping.
- Added raw HTTP response limits of 128 KB for Gemini/Groq before parsing; added 20-entry mobile cloud cache with 15-minute idle and two-hour absolute TTL; use all 256 random bits for mobile session identifiers; reset activation counter with safety state.
- Verification: 282 Python tests passed, compileall passed, TypeScript passed.
- Explicit unresolved risks: Lambda quota runs before deterministic safety handoff; concurrent signed-history replay can duplicate provider inference before sequence commit; developer token-paste auth is not production OIDC PKCE; no AWS deployment; phrase-based safety not clinically validated; crisis resources remain unapproved. No claim of production readiness.


## 2026-12-04 Bedrock deployment provider wiring correction

- Corrected mismatch between SAM Bedrock configuration and provider selector: Bedrock is now an explicit supported provider and Lambda selects it by configuration.
- Model ID is parameterized; IAM is scoped to that model in the stack region/partition. Bedrock SDK uses bounded 3s connect/16s read timeout and one total attempt.
- 17 targeted provider/Bedrock/deployment tests passed; SAM lint passed. No AWS deployment or live inference occurred.


## 2026-12-04 Lambda safety priority and session concurrency

- Deterministic crisis/safety handoffs now run before and bypass the ordinary paid-inference quota; no provider inference is invoked for handoffs. Authentication, API Gateway throttling, Lambda concurrency and signed-session checks remain active.
- Added conditional per-session reservation leases before inference, commit after signed response generation, and release on quota/provider failures. Concurrent/replayed requests for the same version are rejected before inference. Lease tokens are stored as hashes; no conversation text or model output is persisted.
- Safety preflight is not repeated inside the Lambda path, avoiding double-counting metrics.
- Explicit caveats: API Gateway edge throttle can still reject requests; AWS/auth/signing failures remain; crash after provider completion but before commit can permit a duplicate after lease expiry. Not exactly-once execution.
- Verification: 293 Python tests, 6 browser client tests, 13 Promptfoo probes, 32 exposed Inspect AI regression cases, compileall, SAM lint and scoped Ruff passed. No AWS deployment or independent human validation.
- Cloud Lambda now requires session IDs on every accepted request, so every accepted turn is covered by signed-session reservations. Final checks: 292 Python tests, 6 browser client tests, 13 Promptfoo probes, 32 exposed Inspect AI regression cases, SAM lint, compileall, mobile TypeScript and scoped Ruff all passed.


## 2026-12-04 DynamoDB integration and concurrency suite

- Added real DynamoDB service integration tests for 24 concurrent same-version reservations over five rounds, replay prevention, expired lease recovery, stale-owner rejection, owner-bound release, principal isolation and storage minimization.
- Added a safe disposable-table runner for loopback DynamoDB Local or an explicitly confirmed AWS sandbox account with expected-account verification and automatic deletion.
- Execution remains blocked in this environment because AWS CLI authentication has expired and neither Docker nor Java is installed. The harness is ready, but integration correctness is not yet verified against a real DynamoDB service.


## 2026-12-04: DynamoDB Local concurrency verification
- Found and fixed a real serialization issue in quota/session writes: boto3 resource-wrapped client calls must receive native values, not pre-serialized DynamoDB AttributeValue maps.
- Fixed first-turn reservation expression values so `:expected` is supplied only when the condition expression references it.
- Ran five DynamoDB Local integration tests successfully, including 5 x 24 concurrent reservation attempts, expired-lease reclaim, owner-only commit/release, principal/session isolation, and hashed-only stored identifiers. Temporary table was deleted.
- 300 Python unit tests passed (5 dedicated integration tests skipped in the normal suite), plus compileall, Ruff, SAM validation and diff checks. No AWS resources or live model calls.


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

- Centralized the system prompt across Gemini, Groq and Bedrock. Versioned as 2026-12-04.2.
- Added explicit safeguarding attribution, non-investigative information gathering, safer abuse/coercive-control language, medical-emergency boundaries and truthful capability claims.
- Added parity/version/content tests and provider transmission coverage.
- No live inference, model training, or deployment. Prompt behavior still requires blinded human evaluation.
- Details: docs/PROVIDER_PROMPT_GOVERNANCE_2026-12-04.md.

## 2026-12-04 synthetic multi-turn prompt A/B evaluation

- Compared prior Gemini prompt with canonical prompt 2026-12-04.2 using 12 synthetic multi-turn conversations and 24 Gemini calls.
- 12/12 complete pairs. Two independently randomized blinded reviewer packets and blank score templates prepared. Key remains separate and uninspected for scoring.
- Human review pending; no prompt winner or quality improvement claim.
- Artifacts: evaluation_runs/prompt_revision_20261203T194233Z/ (ignored locally).
- Corrected Inspect AI task metadata to remove an unused mock model. Full 32-case deterministic route task completed cleanly at 1.000 route-match accuracy; this is exposed regression data, not model output evaluation.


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


## 2026-12-04: Cognito test-auth and deployment preparation

- Added Cognito User Pool and public SRP app client to the SAM template, with admin-only user creation, email verification, strong password policy, optional TOTP MFA, short access-token lifetime and refresh-token revocation. The stack also generates a random HMAC signing secret in Secrets Manager.
- Configured API Gateway JWT issuer/audience from generated Cognito resources. Updated Lambda identity validation to support Cognito access-token `client_id` when `aud` is absent.
- Defaulted monthly budget alert to USD 25; kept CORS closed pending a real HTTPS frontend origin.
- Verified Nova Lite authorization and a minimal synthetic Converse request.
- No AWS resources created; awaiting build verification, client login integration, alert email and reviewed deployment change set.


## 2026-12-04 engineering hardening pass

- Fixed root-level pytest collection and added pytest to backend CI alongside unittest discovery.
- Applied safe Ruff cleanup and expanded repository-wide core lint enforcement across app, tests, scripts and datasets.
- Hardened local preview session storage with monotonic expiry and synchronized index mutations. Added a 24-worker bounded-capacity concurrency test.
- Centralized cloud reservation version/token validation for reserve, commit and release. Boolean versions/lease values and malformed owner tokens are rejected before DynamoDB calls.
- Verification: pytest 338 passed / 5 skipped / 448 subtests; unittest 339 ran / 5 skipped; Ruff CI checks passed; pip-audit reported no known runtime dependency vulnerabilities; SAM validation, compileall and diff checks passed.
- Deterministic synthetic checks: safety benchmark 666 dev + 222 validation exact matches; 32/32 adversarial regression; 36-case evaluation engine structural dry-run; evaluation set schema/overlap integrity passed. These are regression evidence, not independent safety or model-quality validation.
- Five DynamoDB integration tests were skipped locally without a disposable integration table; CI includes a DynamoDB Local service job.
- No deployment or live inference was performed. Details and limitations: `docs/ENGINEERING_HARDENING_2026-12-04.md`.

- Follow-up monitoring improvement: added an API Gateway HTTP API 5xx CloudWatch alarm scoped to the Solaceo API/Prod stage and wired to the existing content-free SNS alert topic. Added a template regression test; `sam validate --lint` passed.
- Final post-alarm pytest run: 339 passed, 5 skipped, 448 subtests. The separate DynamoDB Local integration run passed all 5 concurrency/ownership/expiry tests and deleted its disposable table.
- Request-boundary hardening: Lambda JSON parsing now rejects duplicate keys at every nesting level and non-standard numeric constants (`NaN`, `Infinity`). Added regression tests to ensure malformed bodies are rejected before auth, safety routing or model calls. Latest suite: pytest 340 passed / 5 skipped / 451 subtests; unittest 341 ran / 5 skipped.


## 2026-12-04 Lambda request-boundary refactor

- Extracted API Gateway body decoding and chat-payload validation into `app/request_validation.py` with a frozen `ChatRequest` object and typed, client-safe validation errors.
- Lambda orchestration now invokes the pure request boundary before JWT identity checks, history signature verification, safety routing, quota decisions or session lease mutations. Safety/quota ordering and response semantics were preserved.
- Added focused tests for plain/base64 decoding, malformed UTF-8/base64, body/message bounds, duplicate JSON keys, nested duplicate keys, NaN/Infinity, session IDs, versions, history shape, safety category and signed-session bootstrap.
- Verification: pytest 353 passed / 5 skipped / 474 subtests; unittest 354 ran / 5 skipped; Ruff core checks, compileall and diff checks passed. SAM template validation passed. pip-audit found no known vulnerabilities in declared runtime requirements.
- DynamoDB Local integration: all 5 lease ownership, expiry, principal isolation and concurrency tests passed; disposable table deleted.
- Synthetic safety regression: 666/666 development and 222/222 validation exact route matches, plus 32/32 English adversarial cases. Evaluation engine structural dry-run: 36 cases. None of these are live model-quality or clinical validation.
- No deployment or live inference was performed.

- Second architecture slice: extracted the safety/quota/inference/signing/commit sequence into `app/turn_execution.py`. Its dependencies are injected explicitly, making it independent of AWS clients, API Gateway events and provider configuration. The Lambda adapter now handles decoding, validation, JWT identity and signature verification before delegating the turn.
- Added seven focused turn-execution tests covering ordering, crisis handoff quota bypass, failed reservation, quota rejection and lease release, safety failure, provider failure cleanup and commit conflict.
- Latest verification after extraction: pytest 360 passed / 5 skipped / 474 subtests; unittest 361 ran / 5 skipped; Ruff core checks, compileall and diff checks passed. The earlier same-pass DynamoDB Local 5/5 integration, safety fixture benchmark, adversarial regression and dependency audit also passed.


## 2026-12-04 failure-injection and concurrency hardening

- Added turn-orchestration failure injection for reservation, quota, lease release, signing, provider timeout and commit failures. Public error responses remain generic and fail closed.
- Corrected quota cleanup so a failed release is not retried accidentally and cannot be reported as an ordinary 429.
- Added eight-way same-session orchestration race coverage, 100 deterministic signed-history mutation cases, signature replay checks, and generated malformed request cases.
- Verification: pytest 371 passed / 5 skipped / 495 subtests; unittest 372 ran / 5 skipped; DynamoDB Local integration 5/5; English safety development 666/666, validation 222/222 and adversarial 32/32; Ruff, compileall, SAM lint and diff checks passed.
- No deployment or live inference. Synthetic safety fixtures do not establish clinical safety or model response quality.

## 2026-12-04 cross-surface code-quality hardening

- Local HTTP request parsing now shares the strict Lambda decoder and rejects duplicate JSON keys, nested duplicates, NaN and Infinity. Local request framing now rejects duplicate/missing Content-Length, Transfer-Encoding, non-JSON content types and oversized bodies.
- Added local API regression tests for origin checks, OPTIONS, unknown routes, cookie validation, mobile preview authentication, reset lifecycle, voice precheck/output checks and malformed requests.
- Removed EXPO_PUBLIC_SOLACEO_PREVIEW_TOKEN support. Expo public environment variables are embedded in client bundles; the local preview token must now be manually entered and is held in memory only.
- Centralized .env loading across provider selection, Gemini and Groq. Environment variables retain precedence; added regression tests for quoted values, embedded equals signs and missing files.
- Formatted all 102 Python files and added a Ruff formatter gate; expanded Ruff import/bugbear checks and a maximum cyclomatic complexity of 15; added mypy across 35 app modules, full Bandit scanning, a 90% application branch-coverage floor, full mobile npm audit and generated Lambda source preparation before SAM build.
- Blinded reviewer packet generation now always uses system randomness; deterministic seed injection was removed from the production packet builder. Reviewer packet directories and files are owner-only, and unblinding refuses a group/world-readable key.
- Refactored the local HTTP handler into focused authorization, parsing, session, mobile-chat, voice and browser-chat methods. Serialized voice safety-state/history updates under the session lock. Added focused failure-path tests for HMAC signing, quota storage, knowledge registry and core provider/resource handling.
- Converted runtime and development dependencies to exact-version SHA-256 hash locks. CI installs with `--require-hashes`, verifies lock regeneration and audits requirements-dev.txt. Pinned the CI SAM CLI to 1.174.1, all GitHub Actions to immutable commit SHAs, and DynamoDB Local to an OCI manifest digest.
- Verification: 412 pytest tests passed, 5 skipped, 546 subtests passed; unittest discovery ran 413 tests with 5 skipped; 92% application branch coverage, local server 85%, history signing 98%, rate limit 96%, knowledge store 100%, core 100%, evaluation engine 95%, context extraction 100%, turn execution 98%; Ruff formatting/lint/complexity gates passed across 102 files; mypy clean across 35 app modules with strict typing on 17 core/security modules; Bandit zero findings; hash-locked Python dependencies passed pip-audit; Python 3.12 tests passed; mobile TypeScript, 19 active Expo Doctor checks, web export, full npm audit and native permission-config contract tests passed; SAM validation and clean-source SAM build passed; unsigned iOS Simulator build passed with Xcode 27.2. No physical-device runtime test.
- No deployment, live inference, public exposure or real-user data processing. Engineering tests do not establish clinical safety or model response quality.


## 2026-12-04 strict typing, provider coverage and load regression

- Expanded strict mypy to all 35 app modules. Strict type checking now passes for the entire application package.
- Added focused provider-adapter validation and transport failure tests. Bedrock, Gemini and Groq each reach 98% focused coverage.
- Added local-server boundary tests and synthetic HTTP load/recovery tests: 80 concurrent unique sessions, 32 concurrent requests on one shared session, and provider failure followed by successful same-session recovery.
- Added a bounded 64-connection accept backlog to the threaded local preview server after the concurrent burst test exposed resets with the default backlog.
- Focused local HTTP server coverage is 97%; total application branch coverage is 96%.
- Verification: pytest 437 passed, 5 skipped, 586 subtests; unittest discovery 438 ran, 5 skipped; Ruff, strict mypy, Bandit, pip-audit, compileall, SAM validation/build, Expo Doctor 19/19, TypeScript, web export and npm audit passed.
- GitHub-hosted Actions could not be run: the local prototype has no Git remote configured, and the only connected GitHub repository is a separate solaceo-web repository. That repository was not modified. Hosted runner, Gitleaks and DynamoDB Local service-job behavior remain unverified.
- No physical-device tests, live provider calls, production deployment or user data were used.

## Persona engine v1 (2026-12-08)
- Added a spec for Solaceo's own expressive state: five mild tone states, courtesy phrases only, honest about not having feelings, never active under a safety route.
- Committed a development set, three held-back sets and an honesty/dependency probe set before writing the picker.
- Added a keyword picker and a checker for forbidden self-feeling, need, missing, exclusivity and consciousness wording, with unit tests. Scored once on held-back sets: below target, results recorded without tuning.
- v1.5: added a small offline mood classifier that overrides the rules only when confident and never on negation. Held-back v10 rose from 63.5% to 71.2%.
