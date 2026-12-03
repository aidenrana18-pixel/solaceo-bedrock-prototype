# Solaceo privacy data-flow inventory

Status: engineering inventory for review, not a privacy notice, legal opinion or completed privacy impact assessment.

## Intended data flow
1. User enters text in a first-party web/mobile client.
2. Client holds the current bounded transcript in volatile memory only.
3. Authenticated request sends current message and bounded history to the API.
4. API Gateway validates configured OIDC JWT issuer and audience.
5. Lambda validates input and derives a pseudonymous account key.
6. Rate-limit and minimal safety-state metadata stores receive only keyed identifiers, counters, route category and expiry metadata.
7. If policy permits generation, bounded conversation context is sent to configured Bedrock model in the configured region.
8. Response returns with no-store headers. Client may display it in volatile memory.
9. On session end, client clears in-memory conversation content.

## Data inventory and status
| Data | Intended location | Current status |
|---|---|---|
| User message text | Client memory and request memory | Current API single-turn only |
| Conversation history | Client memory and request memory | Not implemented in production API |
| OIDC access token | OS secure storage | Provider not selected; no real login |
| Pseudonymous account key | Lambda memory / quota metadata | Implemented |
| Request quota counters | DynamoDB | Template only; not deployed |
| Safety route metadata | Proposed separate DynamoDB table | Design only; not implemented |
| Model prompt/context | Bedrock request | Live access blocked; no live test |
| Application transcript logs | Nowhere | Prohibited |
| Product analytics | Nowhere | Not implemented |

## Vendor and platform questions requiring evidence
Bedrock request retention, abuse monitoring, service improvement/training use, region processing and subprocessors; AWS CloudWatch/API Gateway logs and whether request bodies can be captured; mobile OS backups, crash reports, keyboard learning, screenshots/app switcher previews and device compromise; OIDC provider telemetry and cross-border processing; Expo/React Native build services; support access, incident response, deletion and backups.

## Required controls before real data
Complete privacy impact assessment in each launch jurisdiction; review current vendor data-processing terms and regional processing statements; configure log redaction and prove request bodies are not logged; define retention/deletion for metadata, logs, backups and provider records; independent threat modelling and penetration testing; accurate privacy notice and age policy reviewed by counsel; secure token storage and app background privacy tests. No real mental-health data until all reviews are signed off.
