# AWS deployment readiness review

Date: 2026-12-04
Project: authoritative Downloads copy at `/Users/aiden/Downloads/solaceo-bedrock-prototype/`

## Result

**NO-GO for deployment.** Read-only AWS checks succeeded, but required identity, model authorization, and configuration gates remain unresolved. No AWS resources were created, changed, or deleted during this review.

## Verified read-only checks

- AWS CLI authentication is currently valid: STS returned an assumed-role identity.
- Configured default region: `ap-southeast-2`.
- SAM CLI: `1.174.1`.
- `sam validate --lint`: passed.
- The selected model ID `amazon.nova-lite-v1:0` appears in the regional foundation-model catalogue.
- `get-foundation-model-availability` for `amazon.nova-lite-v1:0` returned:
  - agreement availability: `AVAILABLE`
  - entitlement availability: `AVAILABLE`
  - region availability: `AVAILABLE`
  - authorization status: `NOT_AUTHORIZED`
- The read-only CloudFormation stack-name query found no matching active/complete Solaceo stack in `ap-southeast-2`.
- Git working tree was clean at commit `aefcf97` before this review.

## Blocking gates

1. **Account confirmation:** STS authenticated successfully, but the account has not been confirmed by the owner as the intended disposable sandbox. Do not create resources until the owner confirms the exact account.
2. **Bedrock model authorization:** Nova Lite is regionally listed but currently reports `NOT_AUTHORIZED`. Resolve the account/model access restriction and verify authorization before any inference or deployment.
3. **OIDC identity provider:** no issuer URL or audience/client identifier has been selected and configured.
4. **Web origin:** no final HTTPS origin has been supplied for `AllowedWebOrigin`.
5. **Signing secret:** no approved Secrets Manager ARN is available. A stable random key of at least 32 bytes must be created only after account confirmation.
6. **Budget alert:** no alert email or approved monthly USD threshold has been supplied. A budget alert is not a hard spending cap.
7. **Python 3.12 build:** this Mac has Python 3.15 and no detected Python 3.12 executable. Docker is unavailable, so a local SAM package build remains unverified. CI is configured to build with Python 3.12, but no CI result has been inspected in this review.
8. **Deployment permissions:** the active identity is an assumed role named `AccountFullAccessRole`. Prefer a dedicated, least-privilege deployment role rather than deploying with broad account access.

## Template review notes

- The SAM template targets Python 3.12 Lambda, arm64, a 20-second timeout, API Gateway HTTP API JWT authorization, a DynamoDB on-demand table with TTL and encryption, Bedrock invocation, Secrets Manager access, CloudWatch alarms, SNS alerts, and an AWS Budgets monthly alert.
- The budget is alerting only. It does not cap spend or prevent inference.
- The template does not host the frontend. A real HTTPS origin and separate hosting decision are required.
- Browser/mobile cloud authentication is currently a developer token-paste bridge, not an end-user OIDC authorization-code/PKCE sign-in flow.
- The Lambda's Bedrock adapter calls the Converse API. The policy grants `bedrock:InvokeModel`, which is the corresponding model-invocation permission.
- The template should not be treated as public-release infrastructure. Independent security, privacy, safeguarding and clinical review remain outstanding.

## Safe next sequence

1. Owner confirms the exact AWS account is a disposable sandbox and approves a region and maximum test spend.
2. Resolve Bedrock authorization for the selected model, then verify `authorizationStatus=AUTHORIZED`.
3. Select/configure the OIDC provider and provide exact issuer and audience.
4. Decide the HTTPS frontend origin and budget alert email/threshold.
5. Create the signing secret in the confirmed sandbox; record only its ARN.
6. Complete a Python 3.12 SAM build in CI or a compatible isolated environment.
7. Review the SAM change set and resource/cost estimate before any stack creation.
8. Deploy only after a separate explicit confirmation of the reviewed change set.

## Safety boundary

This review used read-only AWS APIs only. It did not request model access, create secrets, create budgets, subscribe email addresses, create CloudFormation stacks, invoke Bedrock, or send application data to AWS.
