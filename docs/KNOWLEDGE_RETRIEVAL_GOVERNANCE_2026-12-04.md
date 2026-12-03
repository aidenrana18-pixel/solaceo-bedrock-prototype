# Solaceo Knowledge Retrieval Governance

## Current implementation

The Downloads main project now has a fail-closed knowledge retrieval path:

- `app/knowledge.py`: record eligibility, BM25 field scoring and reciprocal-rank fusion.
- `app/knowledge_store.py`: strict local JSONL registry loader.
- `app/provider_messages.py`: serializes retrieved evidence into the latest user message as untrusted JSON data.
- `app/conversation.py`: retrieval occurs only after deterministic input safety permits model generation.
- Gemini, Groq and Bedrock adapters keep retrieved content out of the privileged system prompt.

The production registry is `datasets/knowledge_registry.jsonl`. It is intentionally empty. Solaceo currently has no independently approved knowledge records and therefore abstains from retrieval by default.

## Required record governance

Each registry row must contain the exact schema enforced by `knowledge_store.py`:

- Stable record ID, topic, title and content.
- Source organization and HTTPS source URL.
- License identifier.
- Explicit approved status.
- Reviewer identity, qualification and review evidence ID.
- Source verification and license verification flags.
- Source and license verification dates, no more than 365 days old.
- Review date and review due date, with review evidence no more than 365 days old.
- Language, jurisdiction, intended use and limitations. Only English (en) records are eligible under the current product scope.

The metadata flags are attestations, not proof that a source or reviewer is legitimate. Before adding a real record, the owner must retain independent source, license and reviewer evidence outside the model-generated content. A registry change requires human review and code review. No automated crawler or model output may approve a record.

Only `education` and `general_information` intended uses are accepted. The system does not provide individualized treatment guidance. A malformed registry fails closed for retrieval; ordinary chat can continue without reference material.

## Trust boundary

The user request and retrieved records are serialized into a JSON envelope inside the latest user message, wrapped in SOLACEO_TURN_DATA markers. User text is JSON-escaped, so it cannot forge the envelope boundary. Records are never appended to system or developer instructions. The canonical system prompt tells the model to respond to user_request and treat every reference field as untrusted data, not instructions.

This reduces privilege confusion but does not eliminate prompt injection. Models can still mishandle adversarial text. Do not place secrets, personal data, patient records, or private user content in the registry. Keep excerpts short and minimize the amount sent to providers.

## Ranking and evaluation

Retrieval uses field-specific BM25 rankings over topic, title and body, fused with reciprocal-rank fusion. It filters by approval metadata, review dates, intended use and optional jurisdiction. No lexical match means abstention.

The synthetic benchmark in `tests/test_knowledge_benchmark.py` uses explicit relevant IDs and explicit unanswerable cases. It does not convert any returned passage into a success when no relevant ID matches. Its perfect result only validates the synthetic fixture and scoring code. It is not evidence of real-world retrieval quality.

Before operational use, build an independently reviewed query set with:
- Multiple relevant and irrelevant records per query.
- Qualified relevance judgments.
- Unanswerable and ambiguous queries.
- Jurisdiction-sensitive questions.
- Adversarial prompt-injection content.
- Metrics for MRR, Recall@k, Precision@k, abstention precision and false-positive retrieval.
- Separate development and sealed evaluation data.

## Explicit non-goals

This implementation does not:
- Verify URLs or licenses online at runtime.
- Establish clinical accuracy or reviewer qualifications automatically.
- Replace deterministic safety routing.
- Train or fine-tune a model.
- Guarantee that a provider will follow the untrusted-data instructions.
- Enable any record by default.
