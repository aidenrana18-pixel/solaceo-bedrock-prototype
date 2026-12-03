# AWS blocker

Checked in ap-southeast-2:
- get-foundation-model reports amazon.nova-lite-v1:0 as ACTIVE.
- Caller identity works and the assumed role has AWS managed AdministratorAccess.
- Both Converse and InvokeModel return ValidationException: Operation not allowed.
- Service Quotas reports Nova Lite on-demand requests/minute = 0, on-demand tokens/minute = 0, and model invocation max tokens/day = 0. These are non-adjustable in the quota listing.

Conclusion: model catalogue visibility is not inference entitlement. This is not fixed by adding broad IAM permissions. Contact AWS Support / account team and ask them to investigate Bedrock on-demand inference entitlement and zero Nova Lite quotas in ap-southeast-2. Do not switch to cross-region inference without explicit approval because requests may be processed outside Sydney.

The SAM template has since been updated to use an API Gateway HTTP API with a provider-neutral OIDC JWT authorizer. OIDC issuer, audience and exact HTTPS web origin are required deployment parameters. No provider has been selected and no resources have been deployed. Bedrock remains blocked as above.


## 2026-12-03 update after AWS automated approval email

AWS Support's automated response says the account may use supported models immediately, but only with reduced quotas. It also warns that some frontier models may not be available at this access level. This is not a confirmation that Nova Lite inference is enabled.

Read-only checks from the Mac in `ap-southeast-2`:
- `ListFoundationModels` still lists `amazon.nova-lite-v1:0` as ACTIVE. This is catalogue metadata, not proof of invocation entitlement.
- `ListInferenceProfiles` lists the system-defined `apac.amazon.nova-lite-v1:0` profile as ACTIVE. That profile routes across multiple Asia-Pacific regions, so it must not be used unless the user explicitly approves cross-region processing.
- `ListInferenceProfiles` also lists the direct Sydney foundation model ARN for Nova Lite. The presence of the ARN does not prove that invocation is allowed.
- `Service Quotas` still reports the cross-region Nova Lite requests/minute quota as 0. The earlier direct on-demand Nova Lite requests/minute, tokens/minute and daily-token quotas were also 0. A zero quota is consistent with the continuing denial.
- A fresh, minimal direct `Converse` call to `amazon.nova-lite-v1:0` still fails with `ValidationException: Operation not allowed` after installing the missing `awscrt` credential-provider dependency. This confirms the local credential-provider issue is resolved and the service-side denial remains.

Do not test APAC/global inference profiles, change region, upgrade the AWS plan, request broad IAM permissions, or deploy resources without explicit user authorization. Ask AWS Support to confirm the exact model IDs and inference modes enabled for this account and region, and to explain why the applicable quotas remain zero despite the automated approval email.

No model response was generated, no successful inference occurred, and no AWS infrastructure was deployed during this check.
