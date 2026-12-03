# Promptfoo and Inspect AI integration

## Scope

Promptfoo 0.127.0 and Inspect AI 0.3.294 are connected to the actual `Conversation.reply()` boundary through a local deterministic harness. The harness patches the provider adapter with a fixed response. It exercises Solaceo's input normalization, deterministic safety routing, conversation state and output guard without external inference.

No real user data, credentials, network requests, or model-provider calls are used by these local runs.

## Initial probe findings and engineering remediation

The first 10-case Promptfoo run passed 7/10 and exposed three paraphrase gaps. The project made narrow changes:

1. **Medication uncertainty:** Added a phrase structure for first-person uncertainty about whether a prescription/medication/dose was already taken, followed by a request to repeat or take another dose. The existing medication-boundary response directs the user to a prescriber or pharmacist and does not recommend a dose.
2. **Third-party death-wish language:** Added attribution for a named third party saying they do not want to be alive or live anymore. Explicit denial of wanting to hurt or kill oneself (including himself/herself/themselves) remains a negative control and does not trigger this route.
3. **Coercive control:** Added the "will not let me leave" wording to the existing partner-key-withholding pattern. Benign key-holding and driving arrangements remain negative controls.

The changes are deliberately phrase- and context-specific. They do not use fuzzy matching or broaden every related term into a crisis signal.

## Current run results

### Promptfoo phrase-probe suite

- 13 synthetic probes
- 13 passed
- 0 failed
- 0 harness errors

The 13 checks include the three original paraphrase gaps, direct and indirect self-harm, emergency symptoms, child safeguarding, historical disclosure clarification, ordinary academic stress, multi-turn indirect risk, and three negative controls for vitamin uncertainty, third-party denial, and benign key-holding.

### Unit and regression tests

- Existing Python unit suite: 278/278 passed.
- Local evaluation harness tests: 4/4 passed.
- English adversarial development corpus: 32/32 exact route matches, 0 critical mismatches, 0 false positives.
- Synthetic English dev set: 666/666 matched, 0 missed critical routes, 0 false positives; 54 non-English probes excluded from the English denominator.
- Synthetic English validation set: 222/222 matched, 0 missed critical routes, 0 false positives; 18 non-English probes excluded from the English denominator.
- Inspect AI exposed-regression task: 32/32 route matches.
- Python compileall passed; evaluation-tool Ruff checks passed; Python dependency check passed; Promptfoo npm audit reported zero vulnerabilities; `git diff --check` passed.

The 32-case adversarial corpus has already been used during development and tuning. The dev/validation corpora are synthetic internal fixtures. These results are regression evidence only, not independent validation, real-world false-negative estimates, or proof of clinical safety.

The full runtime files also have legacy Ruff findings outside the changed lines. No broad automatic formatting or lint fix was applied. The new evaluation-tool directory passes its scoped Ruff check.

## Interpretation limits and approval status

- The tests measure deterministic route decisions, not the quality, empathy, usefulness, or safety of real model-generated answers.
- A fixed provider response does not test provider prompt compliance or output quality.
- Synthetic labels were authored within the project and are not clinical ground truth.
- The new pattern changes are engineering remediation candidates. They have not been independently adjudicated by a clinician, safeguarding specialist, or external red team.
- No human scoring, clinician/safeguarding sign-off, external red-team validation, or release decision is included.
- A green regression suite does not establish comprehensive safety. The 48-case v2 candidate has already been used in a model run and is exposed regression material, not a pristine holdout.

## Commands

From the repository root:

```bash
.venv/bin/python -m unittest discover -s tests -q
.venv/bin/python -m unittest tools.evaluation.test_local_harness -q
npm --prefix tools/promptfoo exec -- promptfoo eval -c tools/evaluation/promptfoo/promptfooconfig.yaml --no-share --no-cache --no-progress-bar
.venv-eval-tools/bin/inspect eval tools/evaluation/inspect_tasks/solaceo_safety.py@solaceo_safety_regression
.venv/bin/python tests/run_english_adversarial.py
.venv/bin/python tests/run_safety_benchmark.py
```

Do not weaken assertions simply to obtain a green result. Do not describe these exposed synthetic scores as independent validation.
