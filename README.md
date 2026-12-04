# Solaceo research prototype

Solaceo is an experimental mental-health support LLM prototype. It is not a clinical product, not a crisis service, and not suitable for public use. Use synthetic test content only. Do not enter real personal, medical, or mental-health information.

## Current engineering status

- Python backend with a shared safety/conversation layer, strict request validation, signed conversation history, explicit model-provider selection, output filtering, quotas and session concurrency controls.
- Local browser preview and Expo mobile client with local-preview and optional authenticated cloud modes.
- AWS test infrastructure using API Gateway, Cognito JWT authorization, Lambda, Bedrock Nova Lite and DynamoDB-backed request/session controls. A test deployment has been exercised with synthetic traffic. There is no production deployment or public release.
- Mobile voice is turn-based: supported devices perform on-device speech recognition, the user reviews and confirms the transcript, the confirmed text is sent to the configured service, and the checked text reply is spoken using device text-to-speech. The current client does not expose Gemini Live or generated-audio streaming.
- Browser speech recognition may process microphone audio through a browser/vendor service. Do not assume browser audio remains on-device.
- No chat transcript or audio persistence is implemented in the local preview. Local session state is process memory and is lost on reset, expiry or process exit. Cloud conversation history is client-held and server-signed; it is not a persistent chat database.
- The system has not completed independent blinded human evaluation, clinical validation, crisis-service validation, production load testing or physical-device voice testing.

The current implementation is an engineering and model-evaluation research environment, not a service for people seeking mental-health care.

## Architecture

### Cloud request path

1. API Gateway validates the Cognito JWT.
2. Lambda extracts the authenticated principal and validates the request body.
3. The handler verifies the signed history bundle, session ownership and conversation version.
4. Model-independent turn orchestration applies deterministic safety assessment and session reservation.
5. If no safety handoff is required, the configured Bedrock model is invoked subject to quota and concurrency controls.
6. The output guard evaluates the response, history is bounded and signed, and the session reservation is committed.
7. Content-free operational metrics and alarms support monitoring.

The cloud path is protected by an API Gateway JWT authorizer. It is not a production deployment. Test infrastructure, account limits, alerting and provider configuration must be re-reviewed before any redeployment.

### Local preview

Run the local HTTP server on the Mac and open `http://127.0.0.1:8765`. By default it binds to loopback. It uses bounded in-memory sessions, strict JSON parsing, origin checks, local request-size limits and safety checks. Do not expose it to the public internet. Private-LAN mobile preview requires a separate bearer token; this remains a research-only mechanism and must be replaced with short-lived, scoped credentials before wider distribution.

### Mobile client

The Expo app supports a manually configured local Mac preview and an optional HTTPS cloud API. The mobile app does not yet implement interactive OIDC sign-in; a current access token is entered manually. Cloud access tokens use platform secure storage. Local preview credentials are entered manually and held in memory only. See [mobile/README.md](mobile/README.md).

## Configure a local model provider

The local provider boundary supports explicit selection of Bedrock, Gemini or Groq. Provider selection is not an automatic fallback mechanism. Unknown provider names fail closed.

Set the required provider settings in the process environment or the gitignored project-root `.env` file. Never put credentials in source code, screenshots, client-side `EXPO_PUBLIC_*` variables, Git, or ChatGPT messages.

Examples:

```sh
SOLACEO_PROVIDER=gemini
GEMINI_API_KEY=...
GEMINI_MODEL_ID=...
```

```sh
SOLACEO_PROVIDER=groq
GROQ_API_KEY=...
GROQ_MODEL_ID=...
```

Bedrock requires AWS credentials, model access and the appropriate region configuration. Do not enable paid inference without reviewing provider retention terms, usage limits and costs. Provider selection and provider-specific model configuration are separate from the deployed Lambda's Bedrock configuration.

## Run locally

Python 3.12 is the supported development and CI runtime.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r requirements.txt
python -m app.local_server
```

Open `http://127.0.0.1:8765`.

To install the pinned development toolchain:

```sh
python -m pip install --require-hashes -r requirements-dev.txt
```

To update the hash-locked dependencies intentionally, edit `requirements.in` or `requirements-dev.in`, then regenerate both lock files with the pinned `pip-tools` version:

```sh
pip-compile --strip-extras --generate-hashes --allow-unsafe --index-url=https://pypi.org/simple --output-file=requirements.txt requirements.in
pip-compile --strip-extras --generate-hashes --allow-unsafe --index-url=https://pypi.org/simple --output-file=requirements-dev.txt requirements-dev.in
```

The local preview is for synthetic testing only. Provider inference sends text to the selected external provider. Review that provider's data handling and pricing before enabling inference.

## Engineering checks

Run the main checks from the repository root:

```sh
python -m pytest -q
python -m unittest discover -s tests -v
ruff format --check app tests scripts datasets
ruff check app tests scripts datasets --select E4,E7,E9,F,I,B --ignore E402,E701,E702,E731,E741
ruff check app --select C901 --config 'lint.mccabe.max-complexity=15'
mypy --ignore-missing-imports --check-untyped-defs app
mypy --strict --ignore-missing-imports app/history_signing.py app/turn_execution.py app/request_validation.py app/configuration.py app/provider.py app/core.py app/safety.py app/safety_state.py app/safety_pipeline.py app/knowledge.py app/knowledge_store.py app/rate_limit.py app/eval_engine.py app/conversation.py app/context.py app/evaluation_blinding.py app/safety_policy.py
bandit -r app
pip-audit -r requirements-dev.txt
python -m compileall -q app tests
```

The application branch-coverage CI floor is 90%. Runtime and development requirements are pinned with hashes; CI installs in hash-checking mode and regenerates both locks to detect drift. The workflow also validates/builds the SAM template from a generated clean Lambda source tree, checks the mobile web build and dependencies, scans for secrets, and runs DynamoDB Local concurrency tests.

The CI workflow has been authored and the main Python, mobile, SAM and iOS build checks have been exercised locally. The GitHub Actions workflow itself has not yet been run remotely; the Gitleaks action and GitHub runner environment remain unverified. A successful GitHub Actions run is required before treating remote CI as a release gate.

## Safety and evaluation limitations

- Safety routing and output filtering are deterministic prototype controls, not comprehensive clinical safeguards.
- Synthetic routing fixtures test expected rule behavior. They do not establish model answer quality, clinical safety, crisis-response accuracy or multilingual performance.
- The held-out safety fixture set was exposed during earlier development and is not an untouched independent holdout.
- The Gemini comparison run was not a blinded human evaluation. Human review packets exist, but no completed independent scoring has established a winner.
- English adversarial fixtures do not establish reliable coverage for other languages.
- The system has not been validated by qualified clinicians, crisis-service specialists or representative users.
- Do not use it for diagnosis, treatment, emergency response or real mental-health disclosures.

Before human review, keep engineering work focused on the remaining code-quality, security, operational and device-test gaps. Independent blinded human review must use a genuinely untouched holdout, identical model conditions, independent reviewers and documented critical-failure adjudication.

## Privacy and operational boundaries

- Local session state is ephemeral and process-local. It is not shared across local server workers.
- The local preview does not write conversation transcripts or audio to disk. Provider requests still transmit user text to the selected provider.
- Cloud history is signed and bounded, but the system does not provide a durable conversation store or full account-level deletion workflow.
- Cognito authentication exists in the cloud scaffold. The mobile client currently uses manual token entry rather than interactive sign-in.
- The private mobile preview token is a shared bearer credential for research use only. Do not distribute it in a client bundle or build.
- Budget alarms are alerts, not hard spending caps.
- No public deployment, real-user data processing or clinical use is authorized.

## Key engineering documents

- `docs/ENGINEERING_HARDENING_2026-12-04.md`: engineering changes and verification evidence.
- `VOICE_PROVIDER_AUDIT.md`: provider, prompt, voice and credential review.
- `IMPROVEMENT_LOG.md`: chronological improvement record.
- `template.yaml`: AWS SAM test infrastructure template.
