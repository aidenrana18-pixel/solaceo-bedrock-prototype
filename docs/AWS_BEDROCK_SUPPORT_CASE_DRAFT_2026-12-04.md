# AWS Support case draft: Bedrock Runtime access restriction

## Suggested case details

- **Support Center:** https://console.aws.amazon.com/support/home
- **Service:** Account Activation (`account-management`)
- **Category:** Bedrock Allowlisting (`bedrock-allowlisting`)
- **Issue type:** Customer service / account activation
- **Subject:** Amazon Bedrock Runtime blocked for dedicated Solaceo account: Operation not allowed and Nova Lite quotas are zero
- **Region:** Asia Pacific (Sydney), `ap-southeast-2`
- **Model:** `amazon.nova-lite-v1:0`

## Message to AWS Support

Hello AWS Support,

I created this AWS account specifically for the Solaceo project and am trying to enable Amazon Nova Lite through Amazon Bedrock in the Sydney region (`ap-southeast-2`).

AWS authentication works. The active role has the AWS managed `AdministratorAccess` policy, and IAM policy simulation reports `bedrock:InvokeModel` as allowed. The role also has the AWS Marketplace permissions commonly required for automatic model subscription.

However, a minimal synthetic-only Converse request to `amazon.nova-lite-v1:0` fails with:

`ValidationException: Operation not allowed`

The Bedrock control-plane APIs can list the model, and `GetFoundationModel` reports the model lifecycle as ACTIVE. `GetFoundationModelAvailability` returns:
- agreementAvailability.status: AVAILABLE
- authorizationStatus: NOT_AUTHORIZED
- entitlementAvailability: AVAILABLE
- regionAvailability: AVAILABLE

The Service Quotas API shows the following applied quotas at zero, while the AWS default values are non-zero:

| Quota | Quota code | Applied | AWS default |
|---|---|---:|---:|
| On-demand model inference requests per minute for Amazon Nova Lite | L-E386A278 | 0 | 200 |
| On-demand model inference tokens per minute for Amazon Nova Lite | L-70423BF8 | 0 | 200,000 |
| Model invocation max tokens per day for Amazon Nova Lite | L-45E0AD92 | 0 | 5,760,000,000 |
| Cross-region model inference requests per minute for Amazon Nova Lite | L-89F8391A | 0 | 400 |
| Cross-region model inference tokens per minute for Amazon Nova Lite | L-7C42E72A | 0 | Please verify |

The AWS Bedrock Knowledge Center article on InvokeModel errors states that `ValidationException: Operation not allowed` can indicate an account security restriction and that affected runtime quotas can show zero despite non-zero defaults:
https://repost.aws/knowledge-center/bedrock-invokemodel-api-error

Could you please have the appropriate Account Verification / Bedrock team review this account and confirm:

1. Whether an account-level security, verification, billing, or Bedrock allowlisting restriction is blocking Bedrock Runtime.
2. Whether any outstanding verification or payment action is required from me.
3. Why Nova Lite's applied on-demand inference quotas are zero despite the non-zero AWS defaults.
4. What needs to be done to enable Nova Lite inference in `ap-southeast-2`, including the applicable quota provisioning.

I can provide any additional account verification information through the secure AWS Support Center if required.

Thank you.

## Evidence collected

- STS authentication succeeded.
- IAM role: `arn:aws:iam::475763379175:role/managed/AccountFullAccessRole`.
- Attached policy: `AdministratorAccess`.
- IAM policy simulation: `bedrock:InvokeModel` allowed.
- Model lifecycle: ACTIVE.
- Runtime probe: one minimal synthetic request only; failed with the exact error above.
- No user conversation content, credentials, API keys, signing secrets, or private data were included.

## Do not include

Do not send AWS access keys, secret keys, passwords, payment card numbers, private signing keys, or real user/mental-health conversations in the case.
