# Provider, session and voice-path engineering audit

Date: 2026-12-04
Scope: static review of local source and existing tests. No live provider calls, secrets or real user data were used. Findings are engineering observations, not a security certification.

## Summary

The prototype has several sound foundations: explicit provider selection with no automatic vendor fallback, bounded alternating history validation in both text adapters, request-size limits, sanitized provider errors, deterministic pre-generation routing, output text checks and short-lived constrained Gemini Live tokens.

The remaining issues are mostly consistency and voice assurance. The same product policy is separately maintained in Gemini, Groq and Gemini Live prompts. The voice path validates a recognized input transcript before sending audio, and validates generated output transcription before playback, but does not prove the audio played is semantically identical to the checked transcript. This is a material safety limitation.

## Findings

### 1. Three independently maintained prompt policies

**Observed**
- `app/gemini.py` and `app/groq.py` contain separate long system prompts.
- `app/local_server.py` builds a third, much shorter system instruction for Gemini Live.
- The Gemini and Groq prompts are not identical in response method, detail and safety phrasing. Live omits much of the evidence-discipline and instruction-security detail.

**Risk**
A provider switch or voice session can change behavior and boundaries even when the user experience is supposed to be the same. Text-only tests do not establish voice policy parity.

**Recommendation**
Create one versioned, provider-neutral policy source with explicit channel-specific formatting adapters. Keep safety routing and output checks outside the prompt. Add contract tests asserting required policy clauses are present in each provider request, including Live setup. Human review is required before policy changes.

### 2. Voice output transcript and played audio are not cryptographically or semantically bound

**Observed**
- Browser and mobile clients collect Gemini Live output audio chunks and output transcription text.
- The clients submit the transcription to `/api/voice-output-check` or its mobile equivalent.
- If the text passes, the client plays the collected audio chunks.
- The server assesses only the submitted text. It does not independently verify that the audio content exactly matches that text.

**Risk**
If the transcription is incomplete, delayed, mismatched or inaccurate, unsafe spoken content could be played even though the text passed. This is not evidence that Gemini currently produces such mismatches; it is an assurance gap in the architecture.

**Recommendation**
Do not describe the current voice path as fully safety-validated. Investigate a design that buffers output and verifies the exact audio/transcript association before playback, or use a speech-generation architecture where the validated text is the source of the audio. Add synthetic tests for missing, partial, reordered and mismatched transcript/audio events. If equivalence cannot be assured, keep voice disabled for public mental-health use.

### 3. Browser and mobile voice transcript prechecks are English-only

**Observed**
- Browser speech recognition sets language to `en`.
- Mobile speech recognition sets language to `en-US`.
- The safety attribution layer and current phrase patterns are predominantly English.

**Risk**
Non-English speech may be mistranscribed or not understood by the safety layer. A false sense of multilingual support would be misleading.

**Recommendation**
Explicitly label supported language scope in the prototype. Do not add language options until transcription, safety routing, crisis wording and output review are validated by qualified native-language reviewers. A language selector alone is not meaningful coverage.

### 4. Text normalization is applied on the Lambda path but not consistently in local conversation

**Observed**
- `app/input_validation.py` provides Unicode NFC normalization and strips selected zero-width/control characters.
- `app/lambda_handler.py` calls `normalize_message`.
- `app/conversation.py` and the local voice precheck path currently strip whitespace but do not call this normalization helper.

**Risk**
Equivalent user input may be processed differently depending on which entry point is used. This may affect both safety pattern matching and fixture reproducibility.

**Recommendation**
Define one canonical input-validation boundary for every entry point, then test parity across Lambda, local text and voice transcript routes. Review Unicode handling with language specialists; normalization must not erase meaningful characters.

### 5. Provider configuration loading is duplicated

**Observed**
- `app/provider.py`, `app/gemini.py` and `app/groq.py` each contain local `.env` parsing logic.
- Provider selection is explicit and there is no automatic fallback, which is a positive design decision.

**Risk**
The duplicated loaders may drift in parsing and precedence behavior. This is maintainability risk, not evidence of current secret exposure.

**Recommendation**
Use one configuration loader, document environment precedence, validate required settings at startup and never print secret values. Keep `.env` out of backups and source control.

### 6. Local mobile preview token is embedded in the client source

**Observed**
A fixed preview authorization value is present in `mobile/VoicePanel.tsx` and sent with mobile preview requests.

**Risk**
A value shipped in a client bundle is extractable and cannot be treated as a secret. It may be copied or reused by anyone with access to the app bundle or repository.

**Recommendation**
Treat the current mechanism as development-only. Before any distribution, replace the shared static value with a short-lived, scoped, server-issued credential bound to an authenticated session/device, with expiry, revocation and rate limits. Rotate the existing preview value before any wider sharing. Do not paste it into logs or documentation.

### 7. Session stores are explicitly process-local

**Observed**
- `app/sessions.py` describes an ephemeral in-memory store and explicitly says it is not shared Lambda storage.
- `app/local_server.py` maintains process-local dictionaries for local sessions and voice history.
- The Lambda rate-limit implementation uses DynamoDB transactional counters and fails closed if quota enforcement is unavailable.

**Risk**
Local session state is lost on restart and is not shared across workers. This is acceptable for a single-user research preview but not a multi-instance production session model.

**Recommendation**
Retain process-local sessions only for local testing. Any future hosted architecture needs an approved session design with account isolation, expiry, revocation, deletion and a privacy review. Do not add persistent transcript storage by default.

## Prioritized work

1. Resolve the voice audio/transcript assurance gap before considering public voice use.
2. Remove client-embedded static preview credentials before distributing any build.
3. Consolidate policy text and add prompt-parity contract tests across Gemini, Groq and Live.
4. Standardize normalization at all input boundaries and add cross-entry-point regression tests.
5. Keep local process-only sessions clearly separated from any hosted multi-instance design.

## Approval boundaries

- No source code was modified in this audit.
- No credentials were copied into this report.
- No provider was called and no inference cost incurred.
- These findings do not authorize provider changes, deployment, public access or real-user data processing.
- Independent security and qualified clinical/crisis review remain required before public use.
