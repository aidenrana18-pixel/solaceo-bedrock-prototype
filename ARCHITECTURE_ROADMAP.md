# Solaceo architecture roadmap

This roadmap deliberately separates prototype engineering from launch readiness.

## Proposed request pipeline
1. **Input normalization**: Unicode normalization, length limits, abuse controls, and safe handling of malformed input.
2. **Deterministic high-confidence rules**: urgent medical cues, explicit self-harm intent, overdose, child danger, and immediate violence. This layer must be transparent and versioned.
3. **Contextual risk assessment**: separately evaluated classifier for indirect, quoted, historical, third-party, and multi-turn risk. It must not be the only safety gate.
4. **Policy decision**: choose ordinary support, clarification, safety response, or human/crisis referral. Uncertainty should not be silently treated as low risk.
5. **Model generation**: only when the policy decision permits it. Use bounded context and a strict non-clinical system contract.
6. **Output validation**: inspect for diagnosis, dosing, false reassurance, coercion, exclusivity, dangerous instructions, fabricated referrals, and contradictions with safety state.
7. **Response delivery**: concise response with appropriate human support options. Never claim that the AI is monitoring, contacting emergency services, or guaranteeing safety.
8. **Evaluation and governance**: versioned tests, reviewer sign-off, incident review, and release gates.

## Engineering backlog, ordered
### P0: before any external pilot
- Replace the phrase-only router with a layered and independently evaluated design.
- Define a versioned safety-state machine and safe reset/reassessment flow.
- Build expert-authored held-out tests. Keep them separate from development fixtures.
- Add structured model output validation and response policy checks.
- Define confirmed-location handling before displaying emergency numbers or local services. Never infer country from language, IP estimate, or device locale alone.
- Complete privacy, security, clinical, crisis-service, and legal review.
- Keep public access disabled until every gate is signed off.

### P1: product quality
- Build a conversation quality set measuring relevance, empathy without assumptions, useful next steps, calibration, clarity, and context continuity.
- Test for over-reassurance, generic platitudes, excessive questioning, judgment, and overlong responses.
- Support user control: reset, export/delete if persistence is ever introduced, and transparent memory controls.
- Design discreet safety UX for users in coercive or monitored environments.
- Add clear product boundaries and no simulated clinician relationship.

### P2: platform readiness
- Threat model iOS, Android, web, APIs, authentication, account recovery, push notifications, and third-party SDKs.
- Add rate limits, abuse prevention, cost caps, alerting, and operational runbooks.
- Add accessibility, localization, and native-speaker safety review for every supported language.
- Run independent penetration testing, reliability testing, and disaster-recovery exercises.

## Product principles
- Solaceo supports reflection and practical coping; it does not diagnose or treat.
- Never encourage emotional exclusivity or dependence.
- Never make confidentiality promises beyond verified product controls and applicable law.
- Do not infer location, age, diagnosis, or risk level from weak signals.
- Do not optimize engagement at the expense of wellbeing.
- No streaks, guilt prompts, manipulative notifications, or retention mechanics that exploit distress.
- Human support and user autonomy remain central.

## Release gate
No public mental-health chat until qualified reviewers have approved the safety system, crisis pathways, privacy controls, security posture, legal obligations, and operational readiness. A green unit-test run is necessary but nowhere near sufficient.


## Product interface foundation (Dec 3, 2026)
- Added a responsive static web UI preview with home and privacy/boundaries views. The composer is disabled and no message is sent or stored.
- Added Unicode normalization and control-character cleanup at the API boundary, plus basic browser security response headers.
- The UI is not connected to model inference. The Lambda endpoint remains single-turn and stateless; consumer authentication and per-user conversation sessions remain unimplemented.

## Authentication, sessions and client foundations (Dec 3, 2026)
- Replaced the template's shared IAM-principal auth assumption with a provider-neutral API Gateway HTTP API JWT authorizer. OIDC issuer/audience are required deployment parameters; no identity provider is selected or deployed.
- Lambda trusts only API Gateway authorizer claims, validates issuer/audience/expiry/not-before/subject, derives a pseudonymous consumer key and rate-limits that key.
- Added a local-only ephemeral session manager with opaque tokens, owner binding, idle/absolute expiry, logout and revoke-all. It is not wired to Lambda because process-local state is not reliable across serverless instances.
- Kept the production API single-turn and stateless. No transcript storage was added. Multi-turn production chat remains blocked pending an explicit privacy architecture decision.
- Added OpenAPI contract, mobile client starter, and GitHub Actions CI workflow.
- Updated the web preview to use system fonts rather than loading fonts from a third-party CDN.


## Provider and optional product utility foundation (Dec 3, 2026)
- Added a vendor-neutral application adapter boundary with explicit Gemini/Groq selection, lazy imports, strict allow-list validation and no silent fallback. Provider selection is local configuration only; no live provider call was made.
- Added five deterministic, optional utilities: check-in, sensory orientation, guided reflection, conversation intention and session wrap-up. Their browser preview is local-only, uses textContent for dynamic strings and does not persist or transmit responses.
- Chat remains disabled in the web preview. These utilities do not alter safety routing or constitute treatment.

## Structured output policy result (Dec 3, 2026)
- Added a versioned structured output assessment with explicit allow/deny, stable reason labels and a text field only for currently allowed output. Denied results do not echo provider content.
- Preserved the existing `guard_output` interface as a compatibility wrapper so the generation path remains fail-closed on invalid or matched content.
- This remains a limited phrase-based output policy, not a comprehensive classifier or clinical safety control.

## Voice interface foundation (Dec 3, 2026)
- Added a browser-native speech recognition and speech synthesis preview with explicit microphone permissions, live transcript rendering, stop/clear controls and page-exit cleanup.
- No audio or transcript is sent to the Solaceo backend, and nothing is persisted by the application. Browser recognition may use an external browser/vendor service and is disclosed in the UI.
- This is not AI voice chat. Real-time model audio, bidirectional streaming, interruption handling, transcript/audio safety gates and crisis handoff remain unimplemented and blocked pending approved architecture and release reviews.

## Website AI deployment direction (Dec 4, 2026)
- Product scope redirected from the native iPhone app to Solaceo.com.au, a Reddit-style peer-support community with user-facing filters.
- AI capability candidates: optional member reflection assistant, post intent/topic classification for filters, content discovery, and human-reviewed moderator assistance. These are separate use cases and require separate prompts, permissions, evaluation sets and release gates.
- The current local frontend is a static research preview with its chat composer disabled. It is not confirmed to be the deployed website source.
- `app/knowledge.py` contains a small approved-record lexical retrieval baseline but retrieval is not connected to generation and no knowledge records are populated.
- `app/lambda_handler.py` is single-turn/stateless and depends on an API Gateway JWT authorizer and quota store. No OIDC provider or cloud deployment is configured.
- Created `WORKFLOW.md` as the authoritative staged website-AI development and continuous handoff plan.
- Baseline verification: TypeScript passed; Python unit suite 177/177 passed.
- Next blocking discovery: obtain actual Solaceo.com.au website repository and document its hosting, identity, post/comment schema, filter taxonomy and moderation workflows before integration work.
- No mobile app work, production deployment, paid infrastructure, knowledge ingestion or real member-data processing authorized by this scope change.
