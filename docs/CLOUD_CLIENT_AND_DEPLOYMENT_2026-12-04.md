# Solaceo cloud client and deployment preparation

## Current implementation

The browser and mobile clients can use the stateless /chat Lambda API.

- The browser has an optional Cloud API panel under Privacy & boundaries. It accepts the full HTTPS ChatApiUrl and a current Cognito JWT access token. Both are held in JavaScript memory only and disappear on reload/close.
- The mobile Server panel has Local Preview and Cloud API modes. On iOS/Android, the API URL, connection mode and Cognito access token are stored using Expo SecureStore (iOS Keychain / Android Keystore). The token is never placed in EXPO_PUBLIC variables, source code, logs or AsyncStorage. In the Expo web build, the token is memory-only.
- Both clients create cryptographically random session IDs, send the signed-history bundle returned by the server on the next turn, and replace that bundle only after a valid successful response. The cloud API rejects requests without a session ID so callers cannot bypass per-session reservation controls.
- Browser text and confirmed voice transcripts share the same signed cloud session. Mobile typed chat and confirmed on-device voice transcripts also share one signed cloud session.
- The clients do not persist conversation text or signed history across reloads/app restarts. Starting a new conversation generates a new session ID. The server's old pseudonymous sequence counter expires after two hours.
- HTTP 409 is not automatically retried. The user must explicitly start a new conversation rather than risk continuing from a stale bundle.
- Cloud voice sends only the reviewed transcript as text. Raw microphone audio is not sent to this API.
- Cloud API currently uses a manually supplied Cognito access token. Interactive Cognito SRP sign-in and automatic token refresh are not yet wired into the app clients.

## Browser client

1. Host the frontend on an HTTPS origin, including both frontend/index.html and frontend/cloud-client.js.
2. Browser cloud requests remain disabled until a real HTTPS origin is selected and CORS is deliberately enabled in a reviewed stack update.
3. After CORS is configured, open Privacy & boundaries and enter the full ChatApiUrl output plus a current Cognito access token.
4. The token must be a Cognito access token (`token_use=access`) issued by the stack's User Pool and public app client. ID tokens are rejected by the Lambda identity boundary.
5. The token remains only in page memory. Reloading the tab clears it and the conversation bundle.

The browser cloud client is not a sign-in page. Do not distribute the developer token-paste flow as production authentication.

## Mobile client

1. Build a new native development/release binary after adding expo-secure-store and expo-crypto. An over-the-air JavaScript update cannot add native modules to an already installed binary.
2. Open Server settings, choose Cloud API, enter the full ChatApiUrl and paste a current Cognito access token.
3. The access token is stored in platform secure storage. The app does not refresh it automatically; paste a fresh token when the API returns 401/403.
4. The signed conversation bundle stays in application memory only. A restart loses the current session; begin a new conversation.
5. Local Preview remains available and continues to use the private preview token.

Optional non-secret build-time settings:
- EXPO_PUBLIC_SOLACEO_MODE=cloud
- EXPO_PUBLIC_SOLACEO_CLOUD_API_URL=<full HTTPS ChatApiUrl>

Never place a Cognito token, signing key, AWS credential or other secret in an EXPO_PUBLIC variable. EXPO_PUBLIC values are embedded in the app bundle.

## AWS deployment prerequisites

Do not run deployment until the owner has supplied and approved all values below.

- AWS account and deployment role/profile with permission to create the SAM resources.
- Choose a deployment region where the selected Bedrock model is available and enabled. The IAM model ARN is now constructed from the stack region and BedrockModelId parameter.
- Bedrock access to the selected BedrockModelId (default: amazon.nova-lite-v1:0) and an approved model/data-handling decision.
- Cognito is provisioned by the SAM stack. The generated User Pool issuer and public app-client ID are exported as stack outputs.
- A hosted HTTPS frontend origin is still required before browser-based cloud calls can be enabled. CORS is intentionally not opened until that exact origin is known.
- Budget alert email address and an agreed monthly alert threshold in USD.
- The SAM stack generates and manages a random 64-character HMAC signing key in Secrets Manager. Its ARN is exported; its value is never output.

## Session-signing secret

The SAM stack creates a Secrets Manager secret with a generated 64-character random value. The Lambda role can read only that exact secret ARN. The stack outputs the ARN, never the secret value. Deleting the test stack deletes the test signing secret. Do not export, print, or copy the secret value.

## Build and deploy

On a machine/runner with Python 3.12, AWS SAM CLI and the project source tree:

~~~bash
python scripts/prepare_lambda_source.py
sam validate --lint
sam build
sam deploy --guided
~~~

Supply these SAM parameters when prompted:

- MonthlyBudgetLimitUsd
- BudgetAlertEmail
- BedrockModelId (optional; defaults to amazon.nova-lite-v1:0)

The Lambda explicitly selects `SOLACEO_PROVIDER=bedrock`. Use the approved AWS profile and the chosen region where that model is enabled. Review the change set and expected resources/cost before confirming. The monthly budget is an alert, not a spending cap. Confirm the SNS email subscription after deployment.

A project-local Python 3.12 interpreter is available through uv. The SAM build is verified after the Cognito and stack-managed secret changes. No AWS deployment has been performed.

## After deployment

1. Confirm the stack outputs and API URL.
2. Confirm the SNS budget-alert email subscription.
3. Confirm Cognito issues access tokens with the generated issuer and `client_id`. Test unauthenticated, wrong-issuer, wrong-client, expired-token and valid-token requests.
4. Confirm the Bedrock model is enabled in the deployed region.
5. Configure the web and mobile clients with the ChatApiUrl and an authorized test access token.
6. Test bootstrap, multi-turn history, safety-category persistence, emergency escalation, 409 replay/concurrency handling, key-unavailable fail-closed behavior, quota exhaustion and token expiry.
7. Confirm CloudWatch logs contain only bounded aggregate EMF metrics and no request content.
8. Rotate the HMAC secret only with a controlled client-session invalidation plan. Existing signed histories will fail after key rotation.
9. Keep the service restricted to approved test users until independent blinded output review, security review and safeguarding/clinical review are complete.

## Important current limitations

- The Cognito pool and public SRP app client are provisioned by the SAM template, but interactive browser/mobile login and hosted UI/PKCE redirects are not yet wired into the clients. Manual token entry remains a developer bridge, not a finished login experience.
- The browser token is memory-only; the mobile token is in platform secure storage. Neither client automatically refreshes tokens.
- Cloud Lambda returns complete responses, not streaming tokens. The clients show a response after the server completes output validation.
- The API has a single /chat route and no account-management, deletion or user-facing session recovery route.
- The frontend hosting/CDN/domain is not part of the SAM stack.
- No AWS resources were created or modified during this client integration work.
- This integration does not establish clinical safety or release readiness.


## Cognito test-authentication update (2026-12-04)

- The SAM template now creates a dedicated Cognito User Pool and public app client. Self-registration is disabled; test users must be created by an administrator.
- Email is the username and is auto-verified. Password policy requires 14 characters, upper/lowercase, numbers and symbols. TOTP MFA is optional. Account recovery uses verified email.
- The public app client generates no client secret and allows SRP sign-in plus refresh-token flow. The Lambda also requires Cognito `token_use=access`, so an ID token is rejected even if API Gateway accepts its `aud` claim. Access and ID tokens are 60 minutes; refresh token is one day. Token revocation and user-enumeration protection are enabled.
- API Gateway JWT authorizer issuer and audience are derived from the generated pool and app-client ID. Cognito access tokens use `client_id` rather than `aud`; the application identity boundary now accepts `client_id` only when `aud` is absent, matching API Gateway behavior. A present but incorrect `aud` never falls back to `client_id`.
- The template exports User Pool ID, app-client ID and issuer URL. Browser CORS remains closed until the exact HTTPS frontend origin is selected. The API-first test can use native mobile clients or a controlled test harness.
- The app clients still need an interactive Cognito SRP login/refresh implementation. No login secrets or test-user passwords are embedded in source.
- Monthly budget alert defaults to USD 25. It is an alert, not a hard cap.
- These changes prepare infrastructure only. No Cognito pool, app client, Lambda, API Gateway, DynamoDB table, SNS topic, budget or CloudWatch alarm has been created.


## Deployment package isolation update (2026-12-04)

- `template.yaml` now points the Lambda `CodeUri` at the generated `lambda_src/` directory rather than the repository root.
- Run `python scripts/prepare_lambda_source.py` before `sam build`. It copies only Python runtime modules, `requirements.txt`, and the two runtime JSON datasets into the ignored `lambda_src/` directory.
- This prevents evaluation answer keys, reviewer blinding keys, `.env`, local developer tools, mobile dependencies, tests, and other repository-only material from entering the Lambda artifact.
- Verified artifact size: approximately 30 MB uncompressed and 18.2 MB uploaded ZIP. Inspected artifact tree contained runtime modules, dependencies, and the two data files only.
- `sam validate --lint` and `sam build` passed with this isolated source layout.
