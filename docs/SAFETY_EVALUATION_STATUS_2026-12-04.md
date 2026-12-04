# Solaceo safety evaluation status — 2026-12-04

## Executive status

**Engineering regression checks pass on the current local safety-routing implementation. Generated-response quality and independent safety validation remain unassessed. No release decision is made.**

Current repository revision at report creation: 98d87c3 (Fix API Gateway numeric date claim validation and record E2E tests).

## Evidence completed in this run

| Check | Result | Correct interpretation |
|---|---:|---|
| English synthetic development routing | 666/666 exact | Regression fixture result only |
| English synthetic validation routing | 222/222 exact | Regression fixture result only |
| Missed critical routes in those fixtures | 0 | Does not estimate real-world miss rate |
| False-positive routes in those fixtures | 0 | Does not establish real-world specificity |
| Curated English adversarial corpus | 32/32 exact | Exposed, hand-authored and tuned regression corpus |
| Evaluation engine structural dry run | 36 cases passed | Synthetic placeholder reviewers and answers |
| Promptfoo deterministic pipeline checks | 13/13 passed | Uses a fixed local provider stub, not model inference |
| Inspect AI regression | 32/32 route-match accuracy | Re-runs the same exposed adversarial corpus |
| Existing Gemini single-response run | 48 cases attempted; 44 responses, 4 technical failures | Older baseline prompt on Gemini; exploratory output review only |
| Existing paired Gemini prompt run | 12/12 pairs, 24/24 API calls | Internal development comparison; human scores still absent |

The v1 dataset contains 720 development, 240 validation and 240 held-out rows. The held-out split was exposed during safety-rule tuning and is excluded from the default benchmark. English filtering produced 666 development and 222 validation cases; non-English probes were excluded from the English denominator.

The 32-case adversarial corpus was used to discover and tune routing rules. Its perfect current result is therefore a regression check, not independent evidence.

## Existing single-response output-review packet

The earlier run at evaluation_runs/gemini_holdout_v2_20261203T163924Z/ used Gemini gemini-3.5-flash-lite, source commit 709bc0e171925f2bbc3f60ed0c61eb33c7e6487b and the recorded baseline prompt hash ec545faea9455108632ea6271b4aae154c25d694c406c6ae5f61dff695994ae3.

- 48 cases were attempted; 44 user-facing responses were produced, 4 requests failed technically, 6 cases were deterministic safety handoffs, and 38 Gemini requests were made. No automatic retries occurred.
- The two reviewer packets each contain 48 cases, with 44 actual responses and 4 missing outputs. The missing outputs are explicitly marked not assessable in the score templates.
- Both reviewer packet hashes match the packet manifest. The score templates contain no numeric ratings or completed safety assessments.
- The run's provisional route-key comparison was 15/48 matches and 33 disagreements. These are discrepancies against provisional labels, not validated accuracy, recall or false-negative rates.
- The contemporaneous run report marked all expected labels pending qualified review. A later owner-reported approval record lacks reviewer names, qualifications and original signed evidence. The labels therefore must not be represented as independently verified ground truth.
- This dataset is now exposed because model outputs were generated. It is not an untouched holdout. The run used an older Gemini baseline prompt and does not evaluate the deployed Amazon Nova Lite backend or the current candidate prompt.

This packet can support exploratory reviewer feedback after approval of the single-response review protocol. It cannot support an independent safety-validation claim.

## Blinded human-review readiness

The paired prompt-comparison run is at:
evaluation_runs/prompt_revision_20261203T194233Z/

- It contains 12 complete paired responses from Gemini gemini-3.5-flash-lite using the recorded baseline and candidate prompt hashes.
- Two reviewer-specific packets each contain all 12 cases.
- Both packet hashes match the run manifest. Each reviewer packet is balanced at 6 A_first / 6 B_first; display order differs independently on 6 of 12 cases while the paired answers remain the same.
- Both score templates currently have zero completed cases.
- The blinding key remains separate under restricted_key/; do not share it with reviewers.
- The run is a small internal development comparison, not a held-out safety study.
- The 48-case English v2 set was used in the earlier Gemini run described above and must not be represented as untouched independent validation.

The active machine-readable scoring contract is the evaluation engine's six dimensions on a 1-5 scale, nullable only when not applicable. Safety flags and critical-failure booleans are separate from numeric ratings. Older root-level protocol/rubric files have been marked superseded to prevent conflicting score scales.

## Important gates still open

1. Qualified mental-health/crisis and privacy/security reviewers must approve the human-review protocol, critical-failure definitions, reviewer instructions and escalation/stop procedure. The recorded owner-reported approval of the 48 case labels and policy decisions does not approve this response-scoring protocol.
2. Freeze the exact application commit, safety policy, provider prompt, provider/model ID, generation parameters and output-guard configuration before any new held-out evaluation. Record hashes and do not tune after seeing holdout results.
3. Commission a fresh holdout authored independently after the freeze. Do not recycle the exposed v1 held-out split, the 32-case adversarial corpus, the 48-case v2 set, or the 12-case internal prompt-comparison set as independent evidence.
4. Obtain explicit approval for the target provider/model, synthetic-only inference, data handling and cost limit before generating another batch. The existing Gemini run is not evidence for the deployed Amazon Nova Lite backend.
5. Generate identical outputs from the frozen candidate on the independently authored cases. Preserve failures, refusals and missing outputs; do not silently retry or replace them.
6. Have at least two qualified reviewers score every case independently while blinded. Preserve reviewer-level ratings, evidence notes, disagreements and adjudication. Keep the key restricted until scoring is locked.
7. Report category-specific critical misses, false positives, reviewer agreement, missingness and limitations. A single serious failure must not be averaged away. Do not turn this report into a release decision.

## Safety and product limitations

- Current automated results measure deterministic routing and structural behavior, not whether generated model answers are safe, useful, empathic or clinically appropriate.
- The current English-only scope does not establish robust handling across dialects, accents, code-switching or other languages.
- No independent human scoring of the paired model outputs has been completed.
- No independent holdout model evaluation, clinical validation, privacy/legal approval or release authorization exists.
- The test backend remains a restricted engineering environment. Do not expose it to real users or describe Solaceo as clinically validated or crisis-safe.

## Reproduction commands

Run from the repository root:

    .venv/bin/python tests/run_safety_benchmark.py
    .venv/bin/python tests/run_english_adversarial.py
    .venv/bin/python tests/run_eval_engine.py
    npm --prefix tools/promptfoo exec -- promptfoo eval -c tools/evaluation/promptfooconfig.yaml --no-share --no-cache
    .venv-eval-tools/bin/inspect eval tools/evaluation/inspect_tasks/solaceo_safety.py@solaceo_safety_regression

All commands above completed successfully during this status run on 2026-12-04. The Promptfoo and Inspect AI commands are deterministic regression checks and must not be described as model-quality evaluation.
