# Solaceo provider privacy review

**Review date:** 4 December 2026
**Scope:** Public provider documentation and current adapter configuration
**Status:** Preliminary desk review only. Not legal advice, a contract review, a privacy impact assessment, or approval to send sensitive user data.

## Executive decision

**No provider is approved for real mental-health or other sensitive user data at this checkpoint.** Continue synthetic-only testing.

The runtime default is now Amazon Bedrock, matching the SAM template and the project's Nova direction. Gemini and Groq adapters remain available only by explicit provider selection. This is not a final vendor selection or a claim that Bedrock is safe by default.

Before any real-user exposure, verify the exact account, model, region, retention mode, logging settings, contract, subprocessors, and deletion behavior.

## Provider comparison

| Provider/API | Training / product-improvement use | Retention / logging | Region / residency evidence | Solaceo disposition |
|---|---|---|---|---|
| Amazon Bedrock | AWS states customer prompts and model outputs are not used to train underlying Amazon FMs unless the customer consents. | Per-region account/project retention modes include `none`, `default`, and `aws_review`. `default` may retain data for abuse detection; some models require up to 30-day AWS review retention. | Retention settings are regional and do not automatically propagate. The configured runtime region is `ap-southeast-2`, but model-specific cross-region inference and retention support still need verification. | Preferred first candidate only if Nova Lite supports `none` in the target region, inference logging is disabled, and account settings are independently verified. |
| Gemini Developer API | Unpaid quota / unpaid services: submitted content and responses may be used to improve Google products and may be read/annotated by human reviewers. Paid API: prompts/responses are not used to improve products. | Paid service still logs prompts/responses for a limited period for safety, security, prohibited-use and legal purposes. | Paid-service safety logs may be stored transiently or cached in any country where Google or its agents maintain facilities. This is not an AU residency guarantee. | Do not use unpaid quota with sensitive data. Keep Gemini synthetic-only pending contract, data-region and policy review. Its developer terms also say the API is for professional/business developer use rather than consumer use, restrict API clients likely to be accessed by under-18s, and prohibit clinical practice or medical advice. A self-attested age gate does not itself establish compliance for a future consumer-facing product. |
| GroqCloud | Groq's Services Agreement limits Customer Training Data to providing the Cloud Services to the customer. | Inference data is not retained by default, but may be temporarily logged for reliability or abuse monitoring for up to 30 days. Zero Data Retention (ZDR) can be enabled in Data Controls. | Groq's data documentation says retained customer data is stored in GCP buckets in the United States. Its DPA permits transfers to the United States and other countries where Groq or subprocessors operate. The public documentation reviewed here does not establish Australian processing or data residency for this inference endpoint. | Synthetic-only until ZDR is enabled and verified, regional processing is contractually confirmed, and the DPA is reviewed. |

## Evidence reviewed

### Amazon Bedrock

AWS documents per-region account/project retention modes. A project setting takes precedence over the account setting, and a region not explicitly configured remains in `inherit` and falls back to the model's default. Each model advertises its allowed retention modes, so Nova Lite eligibility for `none` must be checked against the exact model and region rather than assumed. Some models require `aws_review`, with prompts and completions retained within the AWS boundary for up to 30 days. Models under `default` may retain data for abuse detection. AWS says retained data is not shared with third-party model providers. Separately, Bedrock model-invocation logging is disabled by default; if enabled, request/response logs are written to the configured CloudWatch Logs or S3 destination and remain until the logging configuration is deleted.

AWS also states that prompts entered into Amazon FMs and outputs are not used to train the underlying Amazon FMs unless the customer consents.

Sources:
- https://docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html
- https://docs.aws.amazon.com/bedrock/latest/userguide/data-protection.html
- https://docs.aws.amazon.com/bedrock/latest/userguide/model-invocation-logging.html
- https://aws.amazon.com/bedrock/amazon-models/privacy/

**Required verification:** Inspect the effective data-retention mode in `ap-southeast-2` at both account and project scope; verify the exact `amazon.nova-lite-v1:0` allowed modes and any inference-profile behavior; ensure model invocation logging and application payload logging are disabled; confirm the AWS agreement, DPA, support access and subprocessors.

### Gemini Developer API

The Gemini API Additional Terms effective 23 March 2026 require API users to be at least 18, restrict API clients directed to or likely accessed by under-18s, and prohibit use in clinical practice or to provide medical advice. The terms distinguish unpaid and paid services:
- Unpaid services may use submitted prompts and generated responses to improve Google products; human reviewers may read, annotate and process them. The terms explicitly say not to submit sensitive, confidential or personal information to unpaid services.
- Paid services do not use prompts/responses to improve products, but log prompts/responses for a limited period for safety/security and legal purposes. The terms state those logs may be stored transiently or cached in any country where Google or its agents maintain facilities.

Sources:
- https://aistudio.google.com/docs/terms
- https://ai.google.dev/gemini-api/docs/pricing

**Required verification:** Confirm the active Cloud Project has billing and is therefore treated as a Paid Service; inspect exact model and feature terms; confirm the project's eligible regions and data processing terms; do not use the unpaid tier for sensitive content. The adult self-attestation in Solaceo is not proof that a client is not likely to be accessed by minors.

### GroqCloud

Groq's documentation says inference customer data is not retained by default, but may be temporarily logged for platform reliability or abuse investigation for up to 30 days. Groq offers ZDR settings; when enabled, customer data is not retained for those reliability/abuse purposes, although usage metadata remains collected. The documentation states retained customer data is stored in GCP buckets in the United States. Groq's DPA allows transfers to the US and other countries where Groq or subprocessors operate. The DPA allows deletion requests after termination within a maximum of 180 days, subject to legal-retention and backup exceptions. The Services Agreement limits Customer Training Data to providing the service, but that clause alone should not be treated as a complete statement of inference-prompt retention.

Sources:
- https://console.groq.com/docs/your-data
- https://trust.groq.com/faq
- https://console.groq.com/docs/legal/customer-data-processing-addendum
- https://console.groq.com/docs/legal/services-agreement

**Required verification:** Confirm ZDR is enabled at the organization level and applies to the exact inference endpoint; confirm whether reliability/abuse logs are excluded under the chosen setting; confirm exact endpoint processing regions, subprocessor list, cross-border transfer terms, backup deletion schedule and DPA applicability in the signed agreement.

## Current application behavior

- `app/provider.py` defaults to Bedrock and does not automatically fail over between vendors.
- Provider adapters remain available, but Gemini and Groq now fail closed unless SOLACEO_ALLOW_UNREVIEWED_PROVIDERS is explicitly enabled. That override is for synthetic evaluation only. Selecting a provider is a data-handling decision, not just a performance setting.
- Local model inference remains disabled unless the explicit local inference setting is enabled.
- No live model calls were made as part of this review.
- No AWS deployment or account-level provider settings were changed.

## Data minimization, retention and deletion

The application stores conversation text in bounded in-memory state for the local preview. It does not write transcripts to a local transcript database. Local reset removes the session's conversation, voice history and safety state. Mobile/browser cloud session bundles are held client-side and can be cleared/reset. The serverless request path signs and validates client-carried history rather than storing a transcript.

This does **not** delete provider-side safety/abuse logs, network telemetry, backups outside the application's control, or data a user may have shared elsewhere. Do not promise end-to-end deletion from a provider based solely on clearing Solaceo's in-memory state.

## Decision and next actions

1. Keep synthetic-only testing.
2. Verify Bedrock Nova Lite retention mode `none` in the exact AWS region and account/project.
3. Confirm no model invocation logging, request-body logging, transcript analytics, or debug payload capture.
4. Review AWS contractual data processing terms, subprocessors and support access.
5. Keep Gemini and Groq synthetic-only until their separate gates are met. Gemini is not approved for a consumer-facing Solaceo service under the current developer-terms review.
6. Obtain independent privacy/security review and a penetration test before any real-user exposure.

**No provider is approved for sensitive user data at this time.**
