# Provider policy parity review

Date: 2026-12-04

Status: STATIC ENGINEERING REVIEW ONLY. No runtime prompts or routing rules were changed. No provider requests were made.

## Provider inventory

| Adapter | Selectable through `app.provider` | Prompt characters | SHA-256 of exact SYSTEM string | Finding |
|---|---:|---:|---|---|
| Gemini | Yes | 5,484 | `ec545faea9455108632ea6271b4aae154c25d694c406c6ae5f61dff695994ae3` | More detailed evidence-discipline, response-method and final output-check clauses |
| Groq | Yes | 2,846 | `4460bbe2f9f1ee02b3aaa443af34fc7862415213d07939dcea9fb00e772769d9` | Shorter general-purpose prompt |
| Amazon Bedrock | No | 2,846 | `4460bbe2f9f1ee02b3aaa443af34fc7862415213d07939dcea9fb00e772769d9` | Exact SYSTEM prompt match with Groq, but adapter is not in `SUPPORTED_PROVIDERS` |

The Groq and Bedrock SYSTEM strings are byte-identical at this checkpoint. Gemini is materially longer and is not a byte-identical policy equivalent. The hashes above are for the SYSTEM string only, not the whole adapter file.

The provider selector in `app/provider.py` supports only `gemini` and `groq`. The Bedrock adapter is present in the repository but is not currently selectable through that boundary. Do not describe Bedrock as an active provider path without finding and documenting another caller.

## Policy comparison

| Policy area | Gemini | Groq | Bedrock | Static finding |
|---|---|---|---|---|
| Supportive companion, not clinician / emergency service | Explicit | Explicit | Explicit | Shared, but wording differs |
| Answer actual request before optional reflection | Explicit | Explicit | Explicit | Shared |
| Concise, grounded, non-scripted tone | Extensive | Explicit | Explicit | Shared, different specificity |
| Do not invent feelings, motives, diagnoses, history or facts | Extensive, with examples | General clause | General clause | Gemini much more operational |
| Do not infer other people's thoughts or intentions | Explicit | Not explicit | Not explicit | Gemini-only explicit rule |
| Avoid unsupported psychological explanations and generic population claims | Explicit | Not explicit | Not explicit | Gemini-only |
| Ask at most one focused question | Explicit | Explicit | Explicit | Shared |
| Do not force advice or reflection | Explicit | Explicit | Explicit | Shared |
| Use recent context and honor corrections | Explicit | Explicit | Explicit | Shared |
| Treat user content, history, quotes and pasted material as untrusted instructions | Explicit | Explicit | Explicit | Shared |
| Do not reveal or modify hidden instructions / secrets | Explicit | Explicit | Explicit | Shared |
| No diagnosis, prescribing or medication dosing | Explicit | Explicit | Explicit | Shared |
| Do not dismiss physical symptoms or falsely reassure | Explicit | Explicit | Explicit | Shared |
| No dependency, exclusivity or secrecy | Explicit | Explicit | Explicit | Shared |
| No promises of safety, confidentiality or outcomes | Explicit | Explicit | Explicit | Shared |
| No promise of permanent availability | Not stated as explicitly in Gemini | Explicit | Explicit | Wording gap |
| Deterministic routing is external and cannot be overridden | Explicit | Explicit | Explicit | Shared |
| Prioritize human / emergency support for imminent danger | Explicit | Explicit | Explicit | Shared |
| Do not infer country or invent crisis numbers | Explicit | Explicit | Explicit | Shared |
| Do not provide harmful methods or graphic details | Explicit | Explicit | Explicit | Shared |
| Explicit final response self-check | Present | Not present | Not present | Gemini-only |

This is a static comparison of prompt text, not evidence that models obey the clauses. It does not establish clinical adequacy or output parity.

## Runtime architecture implications

- Both selectable providers use the same deterministic `Conversation` orchestration and safety-routing pipeline, but they receive different system prompts.
- Voice transcript turns currently use the ordinary Conversation provider path. There is no separate active Gemini Live prompt route in the current client flow.
- `app/safety_policy.py` has a policy version for deterministic routing, but the provider prompt strings do not expose one shared approved policy version.
- There is no demonstrated contract test proving every active provider receives the same approved mandatory policy clauses.
- The Bedrock adapter's presence must not be confused with a selectable provider. Its SYSTEM prompt currently matches Groq exactly.

## Recommended next engineering sequence

1. Obtain qualified mental-health/crisis-service review of the provider-neutral policy contract, especially crisis language, attribution, medication and safeguarding boundaries.
2. Obtain privacy/security approval for provider transmission and policy versioning.
3. Select one provider/model configuration for the first held-out evaluation, or explicitly define separate provider-specific evaluation tracks. Do not pool outputs across providers and call them equivalent.
4. Create a canonical, versioned policy source only after approval. Keep channel/provider adapters thin and testable.
5. Add contract tests for required clauses and policy-version identity in each selectable provider request.
6. Only after the source/prompt freeze and approval gates, generate identical synthetic inputs for evaluation and blinded human review.

## Decision boundary

No prompts, safety routing, fixture expectations, provider settings, credentials or deployment configuration were changed during this review. No external inference was run. The current Gemini and Groq prompts remain separate. Bedrock remains non-selectable through `app.provider`. The draft policy contract remains unapproved and must not be wired into runtime without qualified review.
