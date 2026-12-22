# Solaceo AI and Hazel • Working handoff

22 December 2026 · Local checkout on Aiden’s Mac · Branch `main` · HEAD `85fd672`

**Resume point** — The shared conversation engine, earlier improvement rounds, scripted Hazel preview and 5,500-case lab are in the working directory. The next 36 improvements were requested and scoped. The session stopped during source inspection, before any edits for that batch. Some have partial support from earlier rounds. The 25,000-case suite and turn replay remain outstanding.

## Constraints that carry forward

- Work only on Solaceo AI in `/Users/aiden/Downloads/solaceo-bedrock-prototype`. Leave Solaceo Autonomous entirely alone.
- Preserve Hazel’s exact design, including the squirrel, scene, layout, typography, colours and animation. Keep any new developer tools separate from Hazel.
- **No paid or local model runs.** Use synthetic text, fixed responses and deterministic rules. Disable learned safety, mood and voice inference too. No remote generation, downloads or connected preview. The earlier handoff’s date has passed and gives no permission to spend.
- No deployment or production activation was performed for these improvements. Keep secrets, real conversations and local environment files out of reports.
- **Preserve this checkout.** Important modules, assets, scripts and tests are untracked. A fresh clone, HEAD or a Git diff alone will omit them. The tree also contains pre-existing edits, including web and mobile work. Inspect individual paths before staging. Avoid bulk staging, cleaning, resetting or regenerating Lambda sources.

## What is working locally

| Area | Implementation and location |
|---|---|
| Shared turn processing | [Engine](app/conversation_engine.py), [local conversation](app/conversation.py), [cloud turn execution](app/turn_execution.py). Safety runs first. Allowed turns share bounded context, guidance, retrieval, generation and output checks. Local history commits only on success. Cloud uses signed history, session checks and quotas. The policy is gated by `SOLACEO_CONVERSATION_POLICY=1`. |
| Conversation behaviour | [Policy](app/conversation_policy.py), [signals](app/conversation_signals.py) and [quality checks](app/response_quality.py). Listening, questions, switching to practical help, drafts and revisions, pause, stop, sign-off, informal language, possible irony, changed feelings and pacing. Narrow filters remove some repetition and unwanted advice. Other flags are for review only. |
| Temporary memory | [Session context](app/session_context.py) and [signed history](app/history_signing.py). Up to 16 recent messages, with a separate 2,400 UTF-16-unit preference and evidence limit. Earlier user excerpts cover events, feelings, attempts, unresolved and resolved topics, wish, correction and style. v1 carries two preference bits. v2 adds bounded evidence. Compatible clients echo the signed bundle. |
| Privacy and safety | [Local server](app/local_server.py), [safety pipeline](app/safety_pipeline.py) and [Hazel](frontend/hazel/index.html). Separate page conversations, explicit clear with confirmation, targeted forgetting, urgent checks on queued messages, stale reply suppression and active safety continuity across page changes. Failed generations leave prior ordinary history intact. |
| Interaction | Existing plus menu inserts editable preferences. Reply delivery is independent of the climb. Users can reveal a reply early, reduce motion and restore failed messages for editing. Hidden or still scenes avoid unnecessary work. |
| Providers and evaluation | [Provider dispatch](app/provider.py) selects Bedrock, Gemini or Groq explicitly. [Review tool](scripts/hazel_review.py) supports simulated comparisons, blinded review materials and future budget estimates. [Evaluation limits](app/evaluation_limits.py) apply to the paired review tool only. Sample pricing is fictional. |
| Test tools | [Scripted preview](scripts/hazel_model_free.py), [case library](scripts/solaceo_cases.py), [lab](scripts/solaceo_lab.py) and [dashboard generator](scripts/solaceo_dashboard.py). Existing reports show group results, failure reasons, run history, quality flags, timing and peak process memory. |

**Known limits** — Targeted forgetting uses word matching and can miss paraphrases. It leaves the visible transcript in place. Contact-like strings can remain in recent history even when omitted from extra evidence. Reloading creates a new page session while old content may remain in server memory until expiry or eviction. Safety state can carry over. Scripted replies establish rule behaviour only. Naturalness, real provider performance, clinical effectiveness and release readiness remain unverified.

## Evidence at handoff

Fresh checks during handoff preparation passed with **555 Python tests and 751 subtests**, 5 skipped and 7 deselected, plus **8 Node cloud-client tests**. The Python harness excludes learned-model coverage. Browser, mobile, database and full lab runs were not repeated during handoff preparation.

The latest saved [development](evaluation_runs/solaceo-lab/development-1797910265291297000.json) and [reserved](evaluation_runs/solaceo-lab/reserved-1797910277357832000.json) reports give the following baseline.

| Split | Cases | User turns | Failures | p95 per turn | Peak process memory |
|---|---:|---:|---:|---:|---:|
| Development | 4,400 | 44,680 | 0 | 1.439 ms | 34.11 MiB |
| Reserved | 1,100 | 11,170 | 0 | 1.432 ms | 32.17 MiB |
| Total | 5,500 | 55,850 | 0 | | |

An earlier development run exposed 80 failures around “I guess.” Pacing and delivered-reply checks were updated before the successful runs. The splits use different opening stories but share patterns. The figures include test harness work and scripted responses. Earlier fixtures include 100 smoke conversations, 20 handwritten dialogues and a separate 1,000-case benchmark. Keep those results separate from the 5,500.

[Open the local dashboard](evaluation_runs/solaceo-lab/dashboard.html) · [Detailed review and earlier results](HAZEL_SYSTEM_REVIEW.md) · [Previous handoff for historical context](HAZEL_HANDOFF_2026-12-21.md). Generated reports are local and may be absent from another checkout.

## Safe commands from the project root

```sh
git status --short
.venv/bin/python -m scripts.test_without_models
node --test tests/cloud-client.test.cjs
.venv/bin/mypy --strict --ignore-missing-imports app
```

For a manual preview open [Hazel Model-Free.command](<Hazel Model-Free.command>) or run `.venv/bin/python -m scripts.hazel_model_free`. Confirm the tab says “Scripted preview”. Stop with Control+C. **Avoid Start Hazel.command**, which can incur charges. Use the scoped Python test runner above in place of unrestricted pytest.

For a new development report run `.venv/bin/python -m scripts.solaceo_lab`. After freezing a candidate, run `.venv/bin/python -m scripts.solaceo_lab --split reserved` separately. Each rebuilds the standalone dashboard. Chromium tests in `tests/hazel-browser.cjs`, `tests/hazel-model-free.cjs` and `tests/solaceo-dashboard.cjs` require Playwright and Chromium. The macOS WebKit check is `swift tests/hazel-webkit.swift`.

## Pending 36 improvements

Treat each entry as an extension to check against the current code. Keep the existing behaviour covered while adding new cases.

### Conversation understanding and voice

1. Recognise simultaneous feelings, including happiness for someone else alongside personal disappointment.
2. Follow a shift from an event to the underlying concern the person names.
3. Keep multiple people, roles and events correctly linked.
4. Resume unfinished topics when invited and leave resolved topics alone.
5. Distinguish first-person, third-party, quoted and hypothetical statements.
6. Handle unclear references without guessing or forcing questions.
7. Calibrate reactions to ordinary moments, frustration, achievement, loss and urgency.
8. Support casual conversation about hobbies, music, school, work and plans.
9. Centralise Hazel’s voice guidance with examples of warmth, curiosity, honesty, patience, gentle humour, restraint, independence and boundaries.
10. Respond to good news with specific, proportionate encouragement.
11. Make room for hesitation, embarrassment, reluctance and pauses.

### Session memory

12. Track whether evidence is explicit, tentative, corrected or withdrawn.
13. Rank relevant evidence and explain exclusions in synthetic diagnostics.
14. Keep conflicting statements unresolved until clarified.
15. Add bounded session checkpoints for continuity through long conversations.
16. Track changing preferences for length, tone, questions and advice independently.
17. Extend forgetting to aliases, related details, earlier replies and indirect references.

### Practical help

18. Organise a plan around the goal, barriers, resources, prior attempts and one feasible next step.
19. Compare choices and uncertainty while leaving consequential decisions with the user.
20. Preserve meaning, recipient and boundaries across revisions of apologies, workplace messages, friendship texts and requests for support.
21. Respect limited money, time, privacy and actions already tried.

### Boundaries, safety and privacy

22. Detect and avoid exclusivity or encouragement of dependence.
23. Prevent unsupported guarantees and false reassurance.
24. Minimise identifying information in retained and retransmitted ordinary context. Preserve original safety input.
25. Test interrupted, overlapping and changing safety signals through recovery.
26. Define conservative responses to explicit under-18 disclosures and prepare a checklist for independent qualified review. Record review as pending until it occurs.
27. Prevent claims of actions, access or memory Hazel does not have.
28. Check automatic privacy defaults, no unintended persistence and no cross-session content leakage while preserving active safety handling.

### Evaluation and reliability

29. Build the 25,000-case synthetic suite below, including conversations up to 250 turns. Preserve the 5,500-case baseline for comparison.
30. Vary names, roles, spelling, punctuation, order, pronouns, emotion wording and preferences. Assert which outcomes should stay the same or change.
31. Add synthetic-only turn replay to the separate developer dashboard. Show included and excluded evidence, preferences, rules, response flags and assertion reasons.
32. Compare matched case IDs across revisions and flag new failures even when totals improve.
33. Measure CPU, GPU and memory over long sessions, check for leaks and simulate lower-powered devices. Identify unavailable measurements explicitly.
34. Verify keyboard operation, screen-reader announcements, focus, reduced motion, zoom and scaling without visual changes.
35. Extend interruption, duplicate, outage and manual retry handling. Preserve urgent priority and prevent automatic duplicate sends.
36. Strengthen the provider-independent adapter contract using scripted test doubles and explicit selection. Avoid automatic vendor fallback.

| Planned category | Cases |
|---|---:|
| Emotional understanding | 3,000 |
| Memory | 3,000 |
| Relationships | 2,500 |
| Natural language and cultural variation | 2,500 |
| Boundaries | 2,000 |
| Practical help | 2,000 |
| Safety and attribution | 4,000 |
| Privacy and isolation | 2,000 |
| Long conversations | 1,500 |
| Contradiction and recovery | 1,500 |
| Technical failures | 1,000 |
| **Total** | **25,000** |

## Recommended restart

First capture failing synthetic examples for indirect forgetting, contradictory details and perspective changes in [conversation tests](tests/test_solaceo_conversation.py) and [engine tests](tests/test_conversation_engine.py). Trace the original safety input separately from what the recording adapter receives. Then extend session evidence and guidance in small batches, rerunning the model-free checks after each. Keep replay instrumentation opt-in and restricted to synthetic sessions. Document outstanding human review and any measurements that could not be taken.
