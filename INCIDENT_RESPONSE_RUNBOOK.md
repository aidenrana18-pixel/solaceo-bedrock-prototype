# Solaceo security and safety incident runbook (draft)

Status: internal draft. No on-call team, SLA, incident platform, or legal escalation roster has been appointed.

## Immediate containment
1. Prioritize human safety. If there is credible immediate danger, use established emergency escalation channels only where lawful, verified and operational. The current prototype cannot contact emergency services.
2. Disable the affected public route or model invocation if unsafe behavior, unauthorized access, data exposure or cost abuse is suspected.
3. Preserve minimal security evidence without copying mental-health message content into tickets or chat channels.
4. Revoke exposed credentials/tokens and rotate secrets through the approved owner.
5. Restrict access to affected systems and stop deployments until scope is understood.

## Triage categories
- Safety incident: missed or mishandled crisis, dangerous output, dependency/manipulation, unsafe advice.
- Privacy incident: unauthorized access, accidental transcript retention, provider disclosure outside approved terms.
- Security incident: account takeover, token theft, privilege escalation, prompt injection leading to data disclosure.
- Availability/cost incident: denial of service, quota bypass, runaway inference or unexpected AWS spend.

## Required record
Record incident ID, discovery time, affected component/version, category, severity, scope, containment, data types involved (not raw content), actions, owner, legal assessment, user/regulator notification decision, root cause and follow-up.

## Escalation and notification
- Assign an incident commander and privacy/security lead before any pilot.
- Obtain jurisdiction-specific legal advice for breach reporting deadlines and safeguarding obligations.
- Notify affected people and authorities when legally required and through approved channels.
- Do not improvise clinical or emergency advice in incident communications.
- Conduct a blameless post-incident review and add regression tests.

## Recovery gate
Resume service only after the incident owner, security lead, privacy/legal lead and safety/clinical lead approve remediation. Validate in staging, rotate credentials, review logs/telemetry minimization, and monitor service metrics.
