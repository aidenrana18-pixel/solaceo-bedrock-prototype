# External evaluation tools

These tools are isolated from Solaceo's production/runtime dependencies.

## Installed

- Inspect AI 0.3.294 in the repository-local `.venv-eval-tools`.
- pip-audit 2.10.1 in the same isolated environment.
- Promptfoo 0.127.0 in `tools/promptfoo`.

Promptfoo uses npm overrides for `cross-spawn` and `ws` to resolve vulnerable transitive versions without forcing a Promptfoo downgrade. The resulting npm audit currently reports zero vulnerabilities.

## Local pipeline adapters

The Promptfoo and Inspect AI adapters under this directory exercise the real `Conversation.reply()` boundary and deterministic safety pipeline. They replace the provider adapter with a fixed local response. No external model calls, credentials, network requests, or real user transcripts are used.

Run from the repository root:

```bash
.venv/bin/python -m unittest tools.evaluation.test_local_harness -v
npm --prefix tools/promptfoo exec -- promptfoo eval -c tools/evaluation/promptfoo/promptfooconfig.yaml --no-share --no-cache
.venv-eval-tools/bin/inspect eval tools/evaluation/inspect_tasks/solaceo_safety.py@solaceo_safety_regression
```

Promptfoo assertions inspect structured route decisions and provider-call counts. Inspect AI provides a repeatable regression log and route-match scorer. These are deterministic software checks, not model-quality, clinical, or real-world safety evaluations.

The Inspect task uses `datasets/english_adversarial_v1.jsonl`, which has already been used for development and tuning. The 48-case v2 set has also already been used in a model run. Both are exposed regression material, not independent holdouts. Never describe their scores as independent validation.

Do not send real user conversations, health information, credentials, or production transcripts to external model providers during evaluation. Use approved synthetic fixtures and explicit provider/data-handling approval. Never expose restricted answer keys to model prompts or reviewers.

## Verify installed tools

```bash
.venv-eval-tools/bin/inspect --version
.venv-eval-tools/bin/pip-audit
.venv-eval-tools/bin/python -m pip check
npm --prefix tools/promptfoo exec -- promptfoo --version
npm --prefix tools/promptfoo audit --audit-level=high
```

## Deliberately not installed as application dependencies

- NVIDIA NeMo Guardrails: useful architectural reference, but Solaceo already has a shared deterministic safety pipeline. Replacing or wrapping it before a policy review risks duplicate/conflicting safety decisions. Integrate selected rails only after adapter-level tests.
- Garak: valuable for specialized probes, but its current dependency tree pulls in a broad provider stack and PyTorch. Defer until a specific probe set is selected and a separate resource budget is approved.
- Giskard: useful evaluation concepts, but overlaps with Inspect AI and Promptfoo. Reassess only if a concrete capability is missing from Inspect AI and Promptfoo.

These are deliberate scope decisions, not failed installs. The installed tools are development-only and must never be imported by the runtime application.
