# Solaceo privacy notice outline (NOT a legal privacy policy)

Status: internal drafting aid only. Not approved for users. Requires privacy counsel review for each launch jurisdiction and target age group.

## Product and controller identity
- Legal entity and contact details: NOT DECIDED.
- Data controller/processor roles: NOT ASSESSED.
- Privacy contact / DPO where required: NOT APPOINTED.

## Current research prototype data flows
- Local CLI: active conversation context held in process memory; no application transcript database.
- Lambda API: current /chat route accepts one message and returns one response; no conversation persistence in application code.
- Model provider: when inference is enabled, request content is sent to Amazon Bedrock in the configured region. Provider terms, retention, abuse monitoring, subprocessors and cross-border handling must be reviewed before any real user data.
- Rate limiting: pseudonymous account-derived quota key and request counters in DynamoDB if deployed.
- Infrastructure telemetry: AWS service metrics and error counts; no intentional prompt or transcript logging in application code.
- Static web/mobile previews: disabled composer, no account collection, no API call.

## Future notice must explain
1. Who operates Solaceo and how to contact them.
2. Which ages and jurisdictions are eligible.
3. What data is collected, including account, device, support, safety and optional data.
4. Whether mental-health disclosures are processed by a model provider and in which region.
5. Purposes, lawful bases, consent choices and consequences of refusal.
6. Retention periods and deletion behavior across primary systems, backups, vendors and support systems.
7. Whether content is used for model training (must be explicitly verified, never assumed).
8. International transfers, subprocessors and government/legal disclosure handling.
9. User access, correction, export, deletion, complaint and appeal rights.
10. Security controls and breach notification contact.
11. Limits of confidentiality and circumstances where disclosure may be legally required.
12. Clear statement that Solaceo is not a therapist, medical provider or emergency service.

## Prohibited shortcuts
- Do not claim end-to-end encryption unless implemented and independently verified.
- Do not claim anonymity: account identifiers and pseudonymous keys may remain linkable.
- Do not promise that no employee, provider or authority can ever access data.
- Do not claim HIPAA/GDPR/APP compliance without a scoped legal and technical assessment.
- Do not describe the local prototype as production-ready or invite real disclosures.
