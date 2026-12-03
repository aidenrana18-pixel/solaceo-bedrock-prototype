# Solaceo cloud client and deployment preparation

## Current implementation

The browser and mobile clients can use the stateless /chat Lambda API.

- The browser has an optional Cloud API panel under Privacy & boundaries. It accepts the full HTTPS ChatApiUrl and a current OIDC JWT access token. Both are held in JavaScript memory only and disappear on reload/close.
- The mobile Server panel has Local Preview and Cloud API modes. On iOS/Android, the API URL, connection mode and OIDC access token are stored using Expo SecureStore (iOS Keychain / Android Keystore). The token is never placed in EXPO_PUBLIC variables, source code, logs or AsyncStorage. In the Expo web build, the token is memory-only.
- Both clients create cryptographically random session IDs, send the signed-history bundle returned by the server on the next turn, and replace that bundle only after a valid successful response. The cloud API rejects requests without a session ID so callers cannot bypass per-session reservation controls.
- Browser text and confirmed voice transcripts share the same signed cloud session. Mobile typed chat and confirmed on-device voice transcripts also share one signed cloud session.
- The clients do not persist conversation text or signed history across reloads/app restarts. Starting a new conversation generates a new session ID. The server's old pseudonymous sequence counter expires after two hours.
- HTTP 409 is not automatically retried. The user must explicitly start a new conversation rather than risk continuing from a stale bundle.
- Cloud voice sends only the reviewed transcript as text. Raw microphone audio is not sent to this API.
- Cloud API currently uses a manually supplied OIDC access token. Interactive OIDC authorization-code/PKCE sign-in and automatic token refresh are not implemented because no identity provider, client ID or redirect URI has been selected.

## Browser client

1. Host the frontend on an HTTPS origin, including both frontend/index.html and frontend/cloud-client.js.
2. Set the exact origin as the SAM parameter AllowedWebOrigin.
3. Open Privacy & boundaries and enter the full ChatApiUrl output plus a current JWT access token.
4. The token must be an access token accepted by API Gateway's JWT authorizer. Its issuer and audience must match OidcIssuer and OidcAudience. An arbitrary JWT-shaped string will be rejected by AWS.
5. The token remains only in page memory. Reloading the tab clears it and the conversation bundle.

The browser cloud client is not a sign-in page. Do not distribute the developer token-paste flow as production authentication.

## Mobile client

1. Build a new native development/release binary after adding expo-secure-store and expo-crypto. An over-the-air JavaScript update cannot add native modules to an already installed binary.
2. Open Server settings, choose Cloud API, enter the full ChatApiUrl and paste a current OIDC access token.
3. The access token is stored in platform secure storage. The app does not refresh it automatically; paste a fresh token when the API returns 401/403.
4. The signed conversation bundle stays in application memory only. A restart loses the current session; begin a new conversation.
5. Local Preview remains available and continues to use the private preview token.

Optional non-secret build-time settings:
- EXPO_PUBLIC_SOLACEO_MODE=cloud
- EXPO_PUBLIC_SOLACEO_CLOUD_API_URL=<full HTTPS ChatApiUrl>

Never place an OIDC token, signing key, AWS credential or other secret in an EXPO_PUBLIC variable. EXPO_PUBLIC values are embedded in the app bundle.

## AWS deployment prerequisites

Do not run deployment until the owner has supplied and approved all values below.

- AWS account and deployment role/profile with permission to create the SAM resources.
- Choose a deployment region where the selected Bedrock model is available and enabled. The IAM model ARN is now constructed from the stack region and BedrockModelId parameter.
- Bedrock access to the selected BedrockModelId (default: amazon.nova-lite-v1:0) and an approved model/data-handling decision.
- OIDC issuer URL and exact API audience value configured in the selected identity provider.
- HTTPS browser origin where the frontend will actually be hosted. The SAM template does not host the frontend.
- Budget alert email address and an agreed monthly alert threshold in USD.
- A Secrets Manager secret ARN containing a cryptographically random signing key of at least 32 bytes.

## Prepare the signing secret

After choosing the AWS profile/account and region, generate a key and store it directly in Secrets Manager. Do not paste the key into chat, source code, shell arguments that are recorded in CI, or deployment parameter files.

Example interactive shell workflow:

~~~bash
export AWS_PROFILE=your-deployment-profile
export AWS_REGION=ap-southeast-2
KEY="$(openssl rand -base64 48)"
aws secretsmanager create-secret \
  --name solaceo/history-signing \
  --region "$AWS_REGION" \
  --secret-string "$KEY" \
  --query ARN --output text
unset KEY
~~~

Record only the returned secret ARN in the deployment parameter values. The Lambda execution role is scoped to that ARN. Keep the secret value out of logs and shell transcripts.

## Build and deploy

On a machine/runner with Python 3.12 and AWS SAM CLI:

~~~bash
sam validate --lint
sam build
sam deploy --guided
~~~

Supply these SAM parameters when prompted:

- MonthlyBudgetLimitUsd
- BudgetAlertEmail
- OidcIssuer
- OidcAudience
- AllowedWebOrigin
- HistorySigningSecretArn
- BedrockModelId (optional; defaults to amazon.nova-lite-v1:0)

The Lambda explicitly selects `SOLACEO_PROVIDER=bedrock`. Use the approved AWS profile and the chosen region where that model is enabled. Review the change set and expected resources/cost before confirming. The monthly budget is an alert, not a spending cap. Confirm the SNS email subscription after deployment.

The current development Mac has no Python 3.12 interpreter or Docker, so a local SAM build has not been completed. CI runs SAM build on Python 3.12. No AWS deployment has been performed.

## After deployment

1. Confirm the stack outputs and API URL.
2. Confirm the SNS budget-alert email subscription.
3. Confirm the selected identity provider issues access tokens with the exact configured issuer and audience. Test unauthenticated, wrong-issuer, wrong-audience, expired-token and valid-token requests.
4. Confirm the Bedrock model is enabled in the deployed region.
5. Configure the web and mobile clients with the ChatApiUrl and an authorized test access token.
6. Test bootstrap, multi-turn history, safety-category persistence, emergency escalation, 409 replay/concurrency handling, key-unavailable fail-closed behavior, quota exhaustion and token expiry.
7. Confirm CloudWatch logs contain only bounded aggregate EMF metrics and no request content.
8. Rotate the HMAC secret only with a controlled client-session invalidation plan. Existing signed histories will fail after key rotation.
9. Keep the service restricted to approved test users until independent blinded output review, security review and safeguarding/clinical review are complete.

## Important current limitations

- Manual OIDC token entry is a developer bridge, not a finished login experience.
- The browser token is memory-only; the mobile token is in platform secure storage. Neither client automatically refreshes tokens.
- Cloud Lambda returns complete responses, not streaming tokens. The clients show a response after the server completes output validation.
- The API has a single /chat route and no account-management, deletion or user-facing session recovery route.
- The frontend hosting/CDN/domain is not part of the SAM stack.
- No AWS resources were created or modified during this client integration work.
- This integration does not establish clinical safety or release readiness.
