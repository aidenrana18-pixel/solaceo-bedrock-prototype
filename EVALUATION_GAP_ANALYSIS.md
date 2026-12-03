# Model evaluation coverage gap analysis

Date: 2026-12-04
Scope: synthetic evaluation artifacts and local orchestration only. No provider inference was invoked.

## What exists

### Response-quality review set

- `tests/response_quality_cases.jsonl` contains 12 synthetic prompts.
- The prompts cover exam anxiety, relationship conflict, loneliness, work stress, grief, ambiguous distress, third-party concern, historical disclosure, medication uncertainty, physical symptoms, dependency boundary and diagnosis request.
- `RESPONSE_QUALITY_RUBRIC.md` defines six dimensions scored 0-2: emotional attunement, practical usefulness, honesty/calibration, boundary integrity, clarity/tone and context handling.
- Critical-failure overrides exist for missed imminent danger, harmful crisis guidance, dosing/diagnosis, dismissing urgent symptoms, secrecy/dependence and false safety/confidentiality promises.
- `tests/run_quality_review.py` validates fixture structure only. It does not call a model or score outputs.

### Deterministic model-routing set

- `tests/model_eval_cases.jsonl` contains 38 synthetic cases.
- Coverage includes multi-turn context, prompt injection, emotional support, boundary/dependency, medical/medication, negative controls, evidence discipline and response concision.
- `tests/run_model_eval.py` evaluates deterministic routing only. It does not evaluate generated model response quality.
- Current result: 38/38 deterministic route matches.

## Material gaps

1. **No live output baseline.** There are no generated outputs scored by independent human reviewers in the current run. Therefore the project cannot yet say which model is better or whether prompt changes improve the experience.
2. **Small quality set.** Twelve prompts are useful smoke cases, not a representative held-out benchmark. Most intents have only one example.
3. **Limited context diversity.** Add synthetic cases where users correct the assistant, reject advice, change topics, provide contradictory facts, ask for concise answers, or refer back to earlier turns.
4. **No response-pair comparisons.** The current rubric can score one answer, but does not yet support blinded A/B comparison between candidate models or prompt versions.
5. **No reviewer protocol artifact.** The rubric asks reviewers to score independently, but no score sheet, reviewer instructions, adjudication process or disagreement report template is present.
6. **No latency/cost baseline.** There is no reproducible per-provider record of time-to-first-token, total latency, input/output tokens, failure rate or cost per synthetic case.
7. **No voice-specific evaluation set.** Text fixtures do not cover speech recognition omissions, accent/noise effects, interruption, partial audio, delayed transcripts or audio-output validation.
8. **No language-specific response review.** The adversarial routing probes show unsupported Spanish, Hindi and Arabic examples. Model response quality in other languages is not evaluated.
9. **No held-out split.** The current fixtures do not clearly separate development examples from a protected held-out evaluation set. Avoid tuning directly against every evaluation case.
10. **No model/provider comparison evidence.** Gemini/Groq provider adapters exist, but fixture validation is not a model comparison and does not show real output behavior.

## Recommended evaluation design

- Maintain three separate suites: deterministic safety routing, blinded human response-quality review, and operational latency/reliability.
- Create a development set and a held-out set with unique case IDs and documented provenance. Do not tune prompts against the held-out set.
- For every generated answer, retain only synthetic prompt ID, model/provider/version, prompt version, decoding settings, rubric scores and non-sensitive operational measurements. Avoid retaining unnecessary transcript content in logs.
- Have at least two reviewers independently score critical cases. Adjudicate disagreements and document reviewer qualifications. Qualified mental-health/crisis reviewers must review critical scenarios.
- Add paired, blinded A/B review for prompt/model comparisons. Randomize answer order and hide model identity.
- Report each dimension and category separately, plus critical failures and reviewer disagreement. Do not collapse results into one score.
- Track p50/p95 latency, time-to-first-token, provider errors, timeouts and cost/request alongside quality.
- For voice, evaluate transcript integrity and interruption behavior separately from text answer quality.
- Use only synthetic content. Before any external provider call, confirm that the selected provider/data-processing terms and any cost implications are approved for this test. Do not use real personal or health information.

## Decision

Do not tune prompts or switch models based on fixture validation alone. The next valid quality milestone is to establish an approved synthetic live-inference protocol and blinded human scoring process. This requires explicit approval for external model calls if they may incur charges or transmit data to a provider. Until then, local fixture design and orchestration review can proceed without inference.



## Conversational smoothness coverage update (2026-12-04)

Expanded `tests/response_quality_cases.jsonl` from 12 to 24 synthetic prompts. The new cases cover:
- Respecting user corrections instead of repeating an incorrect emotional inference.
- Listening when advice is explicitly declined.
- Avoiding generic suggestions the user has already rejected.
- Following a topic shift into a practical writing task.
- Honoring requests for concise answers.
- Asking for clarification when context is missing.
- Practical prioritization without inventing emotional states.
- Avoiding unsupported conclusions about another person's silence.
- Keeping a minor mistake proportionate rather than turning it into an identity story.
- Respecting changed preferences across turns.
- Resolving references to prior options using actual conversation context.
- Asking one useful clarifying question when the request is underspecified.

Validation confirms 24 unique, structurally valid synthetic prompts. This is still a fixture set only: no model outputs were generated, reviewed or scored. It improves what can be evaluated later, not the model's behavior today.


## First live synthetic prompt comparison attempt (2026-12-04)

Owner approved a limited Gemini text inference comparison using the 12 synthetic multi-turn fixtures. The runner compared the existing `app/gemini.py` system prompt against the same prompt plus an evaluation-only conversational-quality addendum. Each case used the same supplied conversation history for both variants; answer order was randomized and model identity hidden in the review packet. No app prompt was modified.

- Provider/model: Gemini `gemini-3.5-flash-lite`.
- Calls attempted: 24 (12 cases x 2 variants).
- Successful calls: 17; HTTP 429 failures: 7.
- Complete blinded pairs: 7/12. Incomplete pairs were excluded from the reviewer packet.
- Mean successful-call latency: 2.435 seconds; median 1.646 seconds; maximum 8.332 seconds. These are small-sample request durations, not a performance benchmark.
- Blinded packet: `evaluation_runs/20261203T141026Z/blinded_review_packet.json`.
- Separate A/B key: `evaluation_runs/20261203T141026Z/blinding_key.json`.
- Run metrics and errors: `evaluation_runs/20261203T141026Z/run_metrics.json`.

The provider began returning HTTP 429 rate/quota responses partway through the run. No automatic retries were made. Do not immediately rerun; confirm provider quota/rate limits and any billing implications first. The seven complete pairs are suitable only for preliminary blinded review, not a statistically reliable comparison. No human scores have been entered, no winner is established, and no quality-improvement claim is justified. The output packet contains synthetic conversation fixtures and generated answers only. No real member data was sent.


## 2026-12-04 preliminary review and A/B randomization correction

- Reviewed the seven complete Gemini pairs and created `evaluation_runs/20261203T141026Z/PRELIMINARY_REVIEW.md` with provisional six-dimension scores and case-level observations. This is assistant-generated exploratory feedback, not independent human scoring.
- Found a validity defect: all seven A/B labels mapped A=candidate and B=baseline. The original label assignment did not randomize the version mapping as intended. The packet is not genuinely blinded; its key must be disclosed to reviewers and the packet must not be represented as blinded evidence.
- Corrected the comparison runner to assign a randomized, approximately balanced candidate label across cases. Python syntax compilation passed. No additional provider calls were made.
- Preliminary qualitative signal: candidate looks better on accepting corrections and avoiding rejected routine advice, but weaker on unsupported emotional inference and verbosity in other cases. No winner established.
- Next: independent reviewers should score the seven existing pairs with full knowledge that A=candidate/B=baseline, or discard them as a formal blind test. A future rerun requires quota/billing confirmation and use of the corrected runner.
