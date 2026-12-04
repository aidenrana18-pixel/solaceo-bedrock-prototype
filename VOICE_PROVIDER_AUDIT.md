# Provider, session and voice-path engineering audit

Date: 2026-12-04
Scope: static review of local source and existing tests. No live provider calls, secrets or real user data were used. Findings are engineering observations, not a security certification.

## Summary

The prototype has several sound foundations: explicit provider selection with no automatic vendor fallback, one canonical versioned prompt shared across Gemini, Groq and Bedrock, bounded alternating history validation, strict request parsing, sanitized provider errors, deterministic pre-generation routing and output text checks.

The current mobile voice path uses on-device speech recognition, requires transcript review/confirmation, sends confirmed text only, and speaks the checked text reply using device text-to-speech. The current browser voice path also requires transcript confirmation and speaks the checked text reply, but browser speech recognition may process microphone audio through a browser/vendor service. The previous Gemini Live generated-audio path is not exposed by the current client/server routes. Voice remains an experimental feature and does not have clinical or device-level safety validation.

## Findings

### 1. Provider prompt policy is centralized

**Observed**
Gemini, Groq and Bedrock adapters import the same versioned `SYSTEM` prompt from `app/system_prompt.py`. A regression test checks prompt identity and required policy clauses across adapters.

**Status**
The duplicated text-provider prompt issue is resolved. Prompt wording and behavior still require blinded human evaluation; source-level parity does not prove equivalent model behavior. The current app does not expose a Gemini Live setup route.

### 2. The previous generated-audio/transcript mismatch path is no longer exposed

**Observed**
- Mobile speech recognition explicitly requires on-device recognition and presents an editable transcript for confirmation before sending.
- The mobile client sends confirmed text only. The server applies the conversation output check, and device text-to-speech speaks the returned checked text.
- The browser client similarly requires transcript confirmation and uses browser text-to-speech on the checked reply. Browser input speech recognition may rely on a vendor/browser service, which is disclosed in the UI.
- Current routes do not expose Gemini Live audio generation or stream raw generated audio chunks to the client.

**Status**
The specific risk of playing model-generated audio whose content differs from a checked output transcript is not present in the current path because the audio is synthesized from the checked text. This does not establish speech-recognition accuracy, local-only browser processing, or clinical safety. Any future generated-audio/Live feature requires a new threat and assurance review before reintroduction.

### 3. Browser and mobile voice transcript prechecks are English-only

**Observed**
- Browser speech recognition sets language to `en`.
- Mobile speech recognition sets language to `en-US`.
- The safety attribution layer and current phrase patterns are predominantly English.

**Risk**
Non-English speech may be mistranscribed or not understood by the safety layer. A false sense of multilingual support would be misleading.

**Recommendation**
Explicitly label supported language scope in the prototype. Do not add language options until transcription, safety routing, crisis wording and output review are validated by qualified native-language reviewers. A language selector alone is not meaningful coverage.

### 4. Input normalization is shared across current conversation entry points

**Observed**
- `app/input_validation.py` provides Unicode NFC normalization and strips selected zero-width/control characters.
- Lambda request validation and `Conversation.preflight` / `Conversation.reply` call `normalize_message`.
- The local mobile chat route calls the same helper, and the voice precheck delegates to `SafetyPipeline.evaluate_input`, which also normalizes input.

**Status**
The identified entry-point inconsistency is resolved in the current implementation. Regression coverage still needs to be maintained as new entry points are added. Review Unicode handling with language specialists; normalization must not erase meaningful characters.

### 5. Provider configuration loading is centralized

**Observed**
Provider selection and both direct text adapters now use `app/configuration.py` for the same small, non-overriding local `.env` parser. The process environment retains precedence. Regression tests cover quoting, embedded equals signs and missing files.

**Status**
The duplicated parsing implementation has been removed. Startup validation of all provider-specific settings remains a separate improvement.

### 6. Local mobile preview token must never be sourced from a public Expo variable

**Observed**
The mobile client previously initialized its local preview bearer token from `EXPO_PUBLIC_SOLACEO_PREVIEW_TOKEN`. Expo inlines `EXPO_PUBLIC_*` values into client bundles, so this would expose the token to anyone who can inspect the app bundle. The client also supports manual entry in Server settings.

**Risk**
A value shipped in a client bundle is extractable and cannot be treated as a secret. A shared local preview token is also a bearer credential and remains suitable only for a tightly controlled research preview.

**Remediation in this engineering pass**
The environment-variable path has been removed. The token now starts empty and can only be entered manually in Server settings, where it is held in application memory. A static regression test prevents reintroducing the public environment variable.

**Remaining requirement**
Before any distribution beyond the private research environment, replace the shared preview bearer token with a short-lived, scoped, server-issued credential bound to an authenticated session/device, with expiry, revocation and rate limits. Do not paste credentials into logs or documentation.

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

1. Complete native iOS/Android device testing for on-device recognition, transcript confirmation, reset and checked text-to-speech. Keep generated-audio/Live routes disabled.
2. Replace the shared local preview bearer token with short-lived, scoped server-issued credentials before any wider distribution.
3. Complete blinded human evaluation of the canonical prompt and live model outputs.
4. Add language support only after native-speaker and crisis-service review.
5. Keep local process-only sessions clearly separated from any hosted multi-instance design.

## Follow-up engineering remediation

A follow-up code-hardening pass on 2026-12-04 removed the mobile preview token's `EXPO_PUBLIC_*` environment-variable source, centralized strict JSON parsing across the local and Lambda request boundaries, and added regression coverage for malformed JSON and local HTTP request framing. The original static-review observations above should be read together with the remediation status recorded under finding 6.

## Approval boundaries

- No credentials were copied into this report.
- No provider was called and no inference cost incurred.
- These findings do not authorize provider changes, deployment, public access or real-user data processing.
- Independent security and qualified clinical/crisis review remain required before public use.
