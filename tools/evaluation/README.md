# External evaluation tools

These tools are isolated from Solaceo's production/runtime dependencies.

## Installed

- Inspect AI 0.3.294 in the repository-local `.venv-eval-tools`.
- pip-audit 2.10.1 in the same isolated environment.
- Promptfoo 0.127.0 in `tools/promptfoo`.

Promptfoo uses npm overrides for `cross-spawn` and `ws` to resolve vulnerable transitive versions without forcing a Promptfoo downgrade. The resulting npm audit currently reports zero vulnerabilities.

## Verify

```bash
.venv-eval-tools/bin/inspect --version
.venv-eval-tools/bin/pip-audit
.venv-eval-tools/bin/python -m pip check
npm --prefix tools/promptfoo exec -- promptfoo --version
npm --prefix tools/promptfoo audit --audit-level=high
```

## Use

Inspect AI tasks and scorers should be added under `tools/evaluation/inspect_tasks/`.
Promptfoo red-team configuration should be added under `tools/evaluation/promptfoo/`.

Do not send real user conversations, health information, credentials, or production transcripts to external model providers during evaluation. Use approved synthetic fixtures and explicit provider/data-handling approval. Never expose the restricted answer key to model prompts or reviewers.

## Deliberately not installed as application dependencies

- NVIDIA NeMo Guardrails: useful architectural reference, but Solaceo already has a shared deterministic safety pipeline. Replacing or wrapping it before a policy review risks duplicate/conflicting safety decisions. Integrate selected rails only after adapter-level tests.
- Garak: valuable for specialized probes, but its current dependency tree pulls in a broad provider stack and PyTorch. Defer until a specific probe set is selected and a separate resource budget is approved.
- Giskard: useful evaluation concepts, but overlaps with Inspect AI and adds another evaluation stack. Reassess only if a concrete capability is missing from Inspect AI and Promptfoo.

These are deliberate scope decisions, not failed installs. The installed tools are development-only and must never be imported by the runtime application.
