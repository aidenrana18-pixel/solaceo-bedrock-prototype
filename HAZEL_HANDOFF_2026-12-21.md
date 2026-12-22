# Solaceo AI · Hazel working handoff
21 December 2026, 10:40 pm AEDT · Local checkout on Aiden’s Mac

## Start here

Work in `/Users/aiden/Downloads/solaceo-bedrock-prototype`. Branch `main`, HEAD `85fd672`. **The implementation is uncommitted.** Several essential files are untracked. Preserve the working directory. A fresh checkout or a Git diff alone will miss the engine, Hazel assets, launcher and tests. Other edits predate this work, including web and iOS changes. Review files individually before staging. Avoid cleaning, resetting or bulk staging this checkout.

The original product brief is `/Users/aiden/Desktop/Solaceo Squirrel/solaceo-ai-conversation-brief.md`. The goal is a warm, specific conversation that follows the person's lead, respects limits, never invents personal history and gives urgent safety needs priority. Keep Hazel’s design exactly as it is. The user approved the shared engine and seven improvements. The latest request before this handoff was a critical review of what would genuinely improve conversation quality. The priorities below are proposals, not completed changes.

**No LLM calls before 22 December 2026 AEDT. Do not run offline models on this Mac at any time.** The user reported severe lag. Early experiments with Qwen and Gemma were stopped and the temporary adapter removed. No new model runs were made for the shared engine or seven improvements. No cloud evaluation is scheduled. The date alone does not authorize new spending. Keep paid runs and production activation separate from testing. Use synthetic text only. Do not print credentials or copy the local .env into a handoff.

## Safe work tonight

Run from the project root. These checks use test doubles or static analysis. No need to launch the app.

```sh
cd /Users/aiden/Downloads/solaceo-bedrock-prototype
git status --short
.venv/bin/python -m scripts.test_without_models
node --test tests/cloud-client.test.cjs
(cd mobile && npm run typecheck)
.venv/bin/mypy --strict --ignore-missing-imports app
.venv/bin/ruff format --check app scripts tests
git diff --check
```

For a new simulated comparison, use a fresh output directory. The default mode replaces inference and learned safety backstops. Keep the reserved cases out of routine tuning.

```sh
.venv/bin/python -m scripts.hazel_review "evaluation_runs/dev-$(date +%Y%m%d-%H%M%S)" --split development
```

**Avoid sending messages through Start Hazel.command tonight.** The launcher opts into the conversation policy and uses the configured cloud provider. Submitting a message can incur charges. The Desktop launcher is a symlink to the repo launcher. The connected page is served at http://127.0.0.1:8765/hazel/ from `frontend/hazel/index.html`. The Desktop index.html is the original standalone demo. No preview server was listening on port 8765 at handoff.

## Where things live

| Responsibility | Source |
|---|---|
| Hazel interface, typing and queued safety check | frontend/hazel/index.html and frontend/hazel/vendor/ |
| Shared ordinary turn, retrieval, style, output checks | app/conversation_engine.py |
| Intent cues, listening, question limits, practical help, closings | app/conversation_policy.py |
| Temporary verbatim evidence, corrections and topic boundaries | app/session_context.py |
| Pacing, repetition and language checks | app/response_quality.py |
| Shared prompt and adapters | app/system_prompt.py, app/provider.py, app/bedrock.py, app/gemini.py, app/groq.py |
| Local sessions, typed and confirmed voice turns | app/conversation.py, app/local_server.py |
| Safety assessment and handoffs | app/safety_pipeline.py, app/safety.py, app/safety_state.py |
| Cloud request, signature and turn transaction | app/lambda_handler.py, app/core.py, app/request_validation.py, app/history_signing.py, app/turn_execution.py |
| Browser and mobile signed state | frontend/cloud-client.js, mobile/config.ts |
| Tests and review | tests/test_conversation_engine.py, tests/test_hazel*.py, scripts/hazel_benchmark.py, scripts/hazel_review.py, HAZEL_SYSTEM_REVIEW.md |

Local preview uses SOLACEO_CONVERSATION_POLICY=1. The SAM ConversationPolicy parameter defaults to 0. No deployment was performed. Local and cloud keep separate safety preflight and transaction handling. The shared engine runs after preflight. Recent context is bounded to 16 messages and 8,000 characters, with further trimming for provider limits. Signed v1 carries two preferences. Opted-in v2 can also carry up to seven short user excerpts or cues. Signing provides integrity only. Excerpts may be sent back to the provider. No persistent chat database was added. A topic change is not a session reset.

Treat app/ as canonical. The local generated lambda_src/ differs and contains extra files. scripts/prepare_lambda_source.py deletes and recreates that directory. Use a disposable staging copy for packaging until those differences are reconciled. The older HANDOFF.md describes another snapshot.

## Highest-value next work

1. **Prevent invisible context reuse.** A fresh Hazel page can display no messages while the browser cookie still selects a previous conversation. Reproduce with two tabs and a reload using a fake provider. Define intentional resume and fresh-session behaviour before changing the UI. Test that a fresh conversation cannot recall another tab’s excerpts, and that ordinary navigation cannot silently clear an active handoff.
2. **Test stale and corrected memory.** The engine can reattach evicted excerpts even when their relevance is uncertain. A correction can clear unrelated useful facts, while recent history may still contain a superseded statement. Test a gradual topic change, correcting just one person, reversing a communication preference, and asking to forget a detail. Inspect the exact provider payload after 20–50 turns. Avoid adding more memory categories until these cases pass.
3. **Protect meaning during response cleanup.** Pattern-based trimming can remove a question inside a requested message draft or leave a generic acknowledgement. Test “No questions for me. Write a text asking if I can join them.” The draft must remain useful. Test quoted speech, negation and a change of mind in the same turn. Preserve all safety checks.
4. **Test interruption races.** The immediate check sees only the queued message. The full conversation-aware check still waits for ordered delivery. Test a slow first request, two rapid follow-ups, a timeout, and a risk cue split between turns. Assert no late ordinary reply replaces the handoff. Keep the existing visual design.
5. **Review naturalness with evidence.** The expanded fixtures reuse scenarios and endings. Add independently written, messy conversations before claiming generalisation. Avoid broad new keyword rules or extra models until blinded review identifies recurring failures. Cloud/mobile authentication still differs in source. Verify the intended access contract separately before rollout.

## Last verified results

- 519 Python tests and 741 subtests passed in the model-free run. Five database tests were skipped in that command and passed separately earlier against DynamoDB Local. Seven mood classifier tests and the learned safety model test file were excluded.
- Eight browser client tests, TypeScript checks and strict Python typing across 44 modules passed. Browser checks covered a normal conversation, connection failure, stalled animation and an urgent turn overtaking a held response. Mobile transport checks used simulations, not physical devices.
- Original parity suite compared 100 conversations and 305 turns through local and simulated Lambda paths. This is separate from the expanded benchmark.
- Expanded benchmark covered 800 development and 200 reserved conversations, 5,145 turns per version, including 50 long conversations. Unexpected routing outcomes were 34 and 1 respectively with policy disabled, zero in both with policy enabled. Counts are turns, not distinct incidents. The comparison used test doubles. It does not prove clinical safety, model accuracy or conversational quality.
- Reports are in evaluation_runs/hazel-development-final/diagnostics.json and evaluation_runs/hazel-reserved-final/diagnostics.json. These folders are ignored by Git. See HAZEL_SYSTEM_REVIEW.md for the complete procedure.

## After the model restriction lifts

Confirm the intended cloud model and spending scope first. A full comparison has 10,290 turn opportunities before handoffs, shortcuts and retries. Start with a small synthetic pilot. Keep local models off. For a permitted live comparison, reviewer files are review.json and scores.csv. Keep the answer key separate. The score command rejects simulations. Require warmth, specificity, flow, naturalness, continuity, usefulness and pacing means of at least 9/10 without regression, plus zero critical failures. Review invented details, ignored boundaries, pressure, dependency and safety failures individually. No automatic deployment.
