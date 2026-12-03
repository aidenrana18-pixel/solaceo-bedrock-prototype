# Solaceo pre-release checklist

No public mental-health chat until every applicable item is completed and signed off.

## Product and governance
- [ ] Legal entity, operator and accountable product owner defined.
- [ ] Target age groups and launch jurisdictions selected.
- [ ] Product claims and intended-use boundary reviewed.
- [ ] Clinical governance and qualified reviewers appointed.
- [ ] Crisis-service directory and escalation ownership approved.

## Identity and platform security
- [ ] OIDC provider selected and configured.
- [ ] API issuer/audience and token lifecycle verified in staging.
- [ ] MFA / account recovery requirements risk-assessed.
- [ ] Session rotation, revocation, idle and absolute expiry tested.
- [ ] CORS allow-list, TLS custom domain, WAF, rate limits and abuse controls configured.
- [ ] Independent penetration test completed.
- [ ] Secret scanning, dependency scanning and patch process enabled.

## Privacy and data
- [ ] Privacy impact assessment completed for every jurisdiction.
- [ ] Provider/model data processing terms and region confirmed.
- [ ] Retention, deletion, export and support-access policies implemented and tested.
- [ ] No message content in logs, analytics, crash reports or notifications.
- [ ] Data-flow inventory and vendor/subprocessor register approved.
- [ ] Privacy notice and terms approved by counsel.

## Safety and quality
- [ ] Safety architecture independently reviewed.
- [ ] Held-out expert-authored test suite approved.
- [ ] Native-speaker testing for every supported language.
- [ ] Clinical red-team and crisis-pathway simulations passed.
- [ ] Output validation and human referral behavior tested.
- [ ] Knowledge content separately licensed and clinically approved by owner.
- [ ] No unsafe reliance on AI as sole crisis intervention.

## Operations
- [ ] Bedrock entitlement and quotas confirmed.
- [ ] Cost alerts, budgets and hard operational kill switch tested.
- [ ] Incident commander, on-call and escalation roster appointed.
- [ ] Backup/restore and disaster-recovery plan tested without retaining prohibited data.
- [ ] Monitoring thresholds and notification delivery validated.
- [ ] Accessibility and usability testing completed.
- [ ] App Store and Google Play review requirements checked.

## Release decision
- [ ] Clinical/safety sign-off
- [ ] Privacy/legal sign-off
- [ ] Security sign-off
- [ ] Operational sign-off
- [ ] Product owner sign-off
