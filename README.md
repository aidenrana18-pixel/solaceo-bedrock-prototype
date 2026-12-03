# Solaceo provider-independent research prototype

An isolated prototype. It does not import, copy, train on, or upload the existing local project, datasets, model weights, or adapters.

## Current scope
- Provider-neutral application boundary with explicit Gemini or Groq adapter selection via `SOLACEO_PROVIDER`
- Default provider: Gemini. Adapter model IDs are configured independently with `GEMINI_MODEL_ID` or `GROQ_MODEL_ID`.
- Provider adapter uses the standard library and the documented OpenAI-compatible endpoint
- No conversation persistence or content logging in the API
- Deterministic pre-generation safety routing and output filtering
- Lambda request handler validates JSON shape, encoding, and request/message size; it does not log request content
- Existing AWS API Gateway, OIDC and DynamoDB quota components remain as an optional, undeployed hosting scaffold. They are not required to run the local prototype.
- Research prototype only, not a clinical product or public mental-health service

## Configure a model provider
1. Choose one supported provider. Gemini keys are created in [Google AI Studio](https://aistudio.google.com/); Groq keys are managed in the Groq console.
2. On your Mac, set the key in the shell. Do not paste it into ChatGPT, source files, screenshots, or Git:
   ```sh
   SOLACEO_PROVIDER=gemini
   GEMINI_API_KEY=your-key
   GEMINI_MODEL_ID=gemini-3.5-flash-lite
   ```
3. The adapter reads the key from the process environment or local gitignored `.env` file. Never commit or share the key.

Set `SOLACEO_PROVIDER=groq` to select Groq instead and configure `GROQ_API_KEY` / `GROQ_MODEL_ID`. Selection is explicit: unknown provider names fail closed and there is no automatic vendor fallback. The Gemini adapter uses the documented `generateContent` endpoint and the Groq adapter uses its OpenAI-compatible chat endpoint.

## Run locally
```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m app.cli
``

Do not enter real personal or health information. Do not expose this prototype publicly. Gemini free-tier content may be used by Google to improve products. This prototype must only use synthetic test content.

## Provider switch
`app/core.py` and `app/conversation.py` call the provider-neutral `app/provider.py` boundary. Gemini and Groq adapters are loaded lazily according to `SOLACEO_PROVIDER`. The Bedrock adapter is not selected by this local provider boundary. The API key is mandatory at runtime. Provider errors are sanitized and response content is size-checked.

## Hosting status
No cloud resources have been deployed. The existing SAM template is still an AWS hosting scaffold with AWS API Gateway, Lambda and DynamoDB quotas. It has not yet been migrated to another hosting provider. Do not deploy it as-is: it needs a secure Gemini secret integration (prefer a managed secret store), provider-specific operational limits, and the identity provider configuration. No AWS credentials or paid resources are needed for local Groq testing.

## Safety limitations
The safety rules are a narrow prototype only. They are not comprehensive, clinically reviewed, or suitable for public use. Do not use real health information.
- `app/context.py` uses narrow, explainable attribution heuristics. It is not a classifier and is not validated.
- `app/safety_state.py` keeps a route active for the session until explicit reset. It does not yet provide a reviewed reassessment flow.
- The router evaluates complete turns independently. This may miss genuinely distributed disclosures and needs an expert-reviewed alternative.
- `tests/model_eval_cases.jsonl` contains synthetic cases. `python tests/run_model_eval.py` validates fixture integrity and deterministic route expectations only. It does not evaluate Groq responses.
- A live model evaluation must be run with synthetic prompts, blinded human review, critical-failure overrides and documented results before any release consideration.

## Consumer identity and authentication
The optional AWS API scaffold uses an API Gateway HTTP API JWT authorizer. No OIDC provider is selected or registered. Provider-specific token claims, account recovery, MFA, deletion, revocation and legal review remain open.

## Privacy and operational notes
- No transcript storage or content logging is implemented in the local prototype.
- The local CLI keeps session context in process memory and clears it on exit.
- Google Gemini is an external processor. Do not send real mental-health or other sensitive conversations during this prototype phase.
- Any future hosted deployment must use a managed secret store, reviewed retention/data-processing terms, per-user quotas, incident response, monitoring that excludes content, and security testing.
- AWS Budgets, if later used, are delayed alerts, not hard spending limits.

## Optional self-guided utilities
The prototype includes a quick check-in, five-senses grounding exercise, guided reflection prompts, conversation intention and optional session wrap-up. These are deterministic and skippable. They do not score mood, diagnose, call a model, or persist responses. They are not clinically validated interventions. The web preview surfaces them locally while keeping the chat composer disabled.

## Product previews
The responsive web and Expo mobile presentation previews remain disconnected from the model/backend. The composer is disabled and warns users not to enter real personal or health information. Native iOS/Android builds and device testing have not been performed.

## Validation
Run:
```sh
python -m unittest discover -s tests -v
python tests/run_adversarial.py
python tests/run_model_eval.py
python tests/run_quality_review.py
python -m compileall -q app tests
``

The latest research preview is not a user-ready app. No public release is authorized.

## Voice interface preview (not AI voice chat)
The web preview now exposes browser-native speech recognition and speech synthesis controls. Recognition requires a supported browser, a secure context (normally HTTPS or localhost), and microphone permission. Browser speech recognition may process audio through a browser/vendor service; do not assume audio stays on-device. The transcript is rendered in the current page only and is not sent to the Solaceo API or persisted by this app. Speech playback reads the recognized transcript using the browser's speech synthesis engine.

This is deliberately not presented as live AI voice chat. It has no model connection, conversational response generation, streaming audio, turn-taking, barge-in/interruption handling, audio transport, persistent safety state, or voice-specific crisis handoff. The normal chat composer remains disabled. Do not enter or speak real personal or health information. A real voice-chat release requires an approved realtime architecture, explicit audio/data disclosures, safety assessment of transcripts and generated speech, interruptible urgent handoffs, privacy/security review and independent clinical/crisis-service sign-off.


## Local AI voice conversation (turn-based research feature)
Run the local voice interface and API together with:
```sh
source .venv/bin/activate
python -m app.local_server
```
Then open http://127.0.0.1:8765. The server binds only to loopback and serves the preview plus a same-origin voice-turn endpoint. It keeps up to 100 ephemeral conversation objects in process memory, keyed by a random HttpOnly, SameSite session cookie. A session is cleared by Reset session or process exit. No transcript or audio is written to disk or logged by this server. Do not expose this server to a network or the public internet.

Voice turns use browser speech recognition, send the resulting text to the local endpoint, route through the existing Conversation pre-generation safety assessment and generated-output guard, then use browser speech synthesis to speak the response. Speech recognition may be processed by a browser/vendor service. Provider inference sends recognized text to the explicitly selected external provider. Provider retention and data terms must be reviewed. Use synthetic content only.

This is turn-based, not continuous realtime audio streaming. It does not support full-duplex audio, model audio generation, barge-in while the model is generating, validated voice-specific crisis detection, or robust session persistence across server restarts. Stop audio interrupts browser playback. The deterministic safety rules remain incomplete and unvalidated. The web text composer remains disabled. No public use or clinical-safety claim is authorized.


## Gemini Live native audio prototype
The local web preview now has an experimental Gemini Live audio path. The browser captures a bounded utterance as PCM, while browser speech recognition produces a text transcript. The transcript must pass the deterministic input safety check before an ephemeral, single-use Live API token is provisioned and the PCM audio is sent directly from the browser to Gemini over a WebSocket. The long-lived Gemini API key remains on the local server. The server binds the token to the selected Live model and audio configuration.

Gemini audio responses arrive as streamed PCM chunks. They are buffered until the provider's output transcription is complete and passes the existing output guard; only then are the audio chunks played. This deliberate buffering preserves the prototype's post-generation text check, at the cost of playback latency. The browser can stop local playback, but true barge-in during model generation is not implemented. Input is captured in up-to-60-second utterances and sent after the user selects Send this turn; this is not continuous microphone streaming. Audio is not saved to disk by this app, but is transmitted to Google for inference. Browser speech recognition may separately process microphone audio through its browser/vendor service.

The feature uses Gemini Live model `gemini-3.8-live`, which is separate from the text model configured in `GEMINI_MODEL_ID`. Only use synthetic prompts during this research phase. A model session can incur audio inference charges. The local setting `SOLACEO_ALLOW_VOICE_INFERENCE=1` is required. The token endpoint is loopback-only and does not return the long-lived API key. No external public hosting is configured.

Important safety limitation: browser speech recognition and transcript-based routing are not a validated speech safety system. Recognition can omit, mistranscribe, or delay words. The Live model can still produce content outside the narrow output checks, and audio remains blocked when the output transcript is absent or denied. This is not a clinically validated or publicly releasable mental-health voice service. No real personal or health disclosures should be used.


## Live voice implementation status update
The local preview now provisions a constrained, one-use Gemini Live API ephemeral token from the backend. The browser connects to the constrained Live WebSocket endpoint directly, so the long-lived Gemini key is never sent to the browser. A synthetic audio-input test against Gemini Live returned streamed audio chunks and an output transcript. A separate synthetic text-to-audio WebSocket test also succeeded. These were synthetic tests only.

The browser currently captures a bounded utterance, runs browser speech recognition, checks that transcript locally through the server, then streams the captured PCM audio in chunks to Gemini Live. This intentionally gates external audio transmission on the transcript check. Gemini audio output arrives in streamed chunks but is buffered until the full output transcript passes the output guard before playback. The Live WebSocket remains open between turns for session context. Stop response closes the active session and stops local playback.

This is not full-duplex continuous microphone streaming or true barge-in during generation. The transcript precheck is not a validated speech safety classifier, and the output transcript guard is incomplete. A complete live voice experience cannot be described as clinically safe or production-ready. Do not use real personal or health disclosures.
