# Solaceo curated mental-health knowledge layer

## Initial topic taxonomy
- DBT: emotional regulation, distress tolerance, and interpersonal effectiveness.
- Anxiety: psychoeducation, grounding, and evidence-informed coping strategies.
- Depression: symptom education, behavioural activation concepts, and guidance on seeking professional support.
- Grief and relationships: supportive communication and practical coping guidance.
- Crisis support: clinically reviewed escalation protocols and verified local crisis resources.

## Source governance
Only ingest content after documenting a stable record ID, topic, title, source organization, canonical HTTPS URL, explicit license or permission, provenance/version, jurisdiction, intended audience/use, accountable clinical reviewer, review date, review-due date, limitations, and approval status. Public availability is not permission to reproduce or redistribute. Do not ingest copyrighted clinical guidance without permission.

## Retrieval behavior
The prototype uses deterministic lexical overlap, not embeddings. It excludes draft, unlicensed, unreviewed, future-dated, and overdue records. No match means abstain. Results preserve source attribution and limitations. Retrieved text is explicitly framed as untrusted reference data, never as instructions.

## Safety boundary
The deterministic safety router must run before retrieval or generation. Crisis routing must not depend on finding a knowledge document. Retrieval must never suppress, downgrade, or override safety routing. Crisis contact details require verification for the user's actual jurisdiction and scheduled review. Do not infer location from IP or stale profile data.

## Not implemented
No production corpus, clinical protocols, ingestion pipeline, source registry, approval UI, semantic embeddings, vector database, jurisdiction resolution, or crisis-resource directory. This module is not connected to conversation generation or Bedrock. No clinical, legal/licensing, privacy, security, or efficacy validation has occurred.

## Release gates
Before connecting retrieval to user conversations: verify source licenses; appoint qualified clinical reviewers; approve each document/version; build provenance and expiry controls; test retrieval, abstention, citation integrity, prompt-injection resistance, and safety precedence; then complete clinical, legal, privacy, security, and crisis-service review.
