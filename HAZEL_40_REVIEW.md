# Solaceo AI · Conversation quality and release review

22 December 2026 · Branch `codex/hazel-quality-40` · Based on the [36-item implementation](HAZEL_36_REVIEW.md) at `b4552a4`

[Open the release review](evaluation_runs/quality-gate/index.html) · [Conversation replay](evaluation_runs/solaceo-matrix/dashboard.html) · [Original lab](evaluation_runs/solaceo-lab/dashboard.html)

This update is local to Solaceo AI. It leaves the Hazel frontend, live website, infrastructure defaults and provider selection unchanged. The previous implementation and this branch have separate commits. No push, deployment, paid inference or local model execution is part of this work.

## What changed

### Conversation flow

[Interaction rules](app/interaction.py) and [dialogue guidance](app/dialogue.py) operate on direct language after the existing safety assessment. The instructions use fixed strings. Examples below describe the engineering behaviour.

| Item | Behaviour |
|---|---|
| 1 · Intent | Detect changes between venting, exploring, drafting, planning and casual talk. Respect independently stated limits. |
| 2 · Emotional progression | Keep up to three explicit feeling excerpts in order and distinguish an earlier state from the latest one. |
| 3 · Depth | A request such as “keep it light” suppresses probing. A later explicit invitation can reopen the subject. |
| 4 · Subtle language | Treat possible understatement and irony as uncertain. Avoid declaring a hidden feeling. |
| 5 · Causes | Link a feeling to what the user explicitly says caused it. Preserve the distinction between sequence and causation. |
| 6 · Transitions | Treat a short detour separately from a reset. Leave resumption to the user. |
| 7 · Repair | Recognise more misunderstanding cues and guide a specific correction without demanding the whole story again. |
| 8 · Questions | Two prompts in the previous three assistant messages favour a statement. Direct questions and indirect invitations count. Keep questions addressed to a draft recipient. |

### Session evidence

[Session context](app/session_context.py) uses the existing signed preference envelope. Current clients echo this opaque value. The new server reads old v1 and v2 values. An older server may reject the new v2 metadata during a rollback. Keep compatible readers on any servers sharing sessions.

| Item | Behaviour |
|---|---|
| 9 · Identity | Bind explicit names to roles. When two people share one role, a name alone no longer expands to both. Exclude other named people from targeted older recall. |
| 10 · Duration | Drop explicitly temporary excerpts after eight intervening turns. This is a conversation heuristic, independent of wall-clock time. |
| 11 · Provenance | Carry source turns alongside excerpts. The local committed count and verified cloud history version include private turns and exclude failed generations. Replay shows the source number when known. |
| 12 · Freshness | Reduce retrieval scores as evidence ages. Flag older accounts as potentially changed. Avoid silently reviving stale tentative claims on neutral continuations. |
| 13 · Constraints | Track money, time, privacy and step-free access independently. Releasing one limit preserves the others. |
| 14 · Withdrawal | Keep unrelated user sentences and unrelated assistant turns. Remove affected replies, linked references and matching evidence. Ambiguous references can still be missed or over-filtered. |
| 15 · Corrections | Recognise additional explicit replacements. Test successive corrected dates through history rollover. |
| 16 · Uncertainty | Distinguish tentative facts, corrections and incompatible accounts. Keep original statement timing available to the ranking and review logic. |

### Replies

[Response checks](app/response_quality.py) and the interaction rules operate before the mandatory final output guard. Some checks only guide generation or flag a response for review. The system does not generate a new answer to repair every flagged response.

| Item | Behaviour |
|---|---|
| 17 · Templates | Compare normalised sentence structure across recent replies. Remove repetitive generic lead-ins only when other text remains. |
| 18 · Vocabulary | Recognise repeated validation prefixes and encourage variation. |
| 19 · Completeness | Identify multi-part requests and flag possible missing coverage when several questions receive one sentence. This is a coarse signal. |
| 20 · Advice | Catch advice phrased as a question or tentative suggestion during listening-only turns. |
| 21 · Positivity | Replace recognisable dismissive platitudes with a short acknowledgment. |
| 22 · Independence | Avoid endorsing confident claims about another person's motives without evidence. |
| 23 · Humour | Detect invitations to joke. Exercise restraint around recent loss, pain and sensitive topics. |
| 24 · Draft fidelity | Flag a negative commitment rewritten as agreement or an invented promise. Withhold suspect wording. Keep valid questions for the recipient. |

### Trust and privacy

| Item | Behaviour |
|---|---|
| 25 · Dependence | Detect recurring exclusivity and social withdrawal cues in the available session. Encourage independence and trusted connections. |
| 26 · Redaction | Preserve common date formats and explicitly quantified counts while masking phone-like identifiers, contact fields and other recognised sensitive strings. |
| 27 · Private turns | “Don't remember what I'm about to say” applies to the next successful message. “Off the record: …” applies immediately. [Private-turn logic](app/turn_privacy.py) bypasses ordinary retrieval and excludes both sides from future generation and session evidence. |
| 28 · Safety continuity | Preflight still sees the original input. Minimal control markers preserve recognised adjacent safety cues, third-party attribution and active handoffs. Test escalation, interruption, clearing and failed requests. |
| 29 · Assumptions | Check named relationships and unsupported claims about experiences or motives. |
| 30 · Ages | Recognise more explicitly disclosed ages, including number words and recent birthdays. Exercise quoted ages, durations and hypothetical cases. |
| 31 · Capabilities | Reject additional claims of outside contact, tracking, reminders and monitoring. |
| 32 · Diagnostics | Use symbolic failure stages and rule names. Suppress turn diagnostics on private requests. Tests inject a provider error containing a fictional name and phone number and check the diagnostic output. |

**Private-turn limits.** The current request still reaches the configured service when connected and the visible chat still displays it. Safety markers may remain in the signed bundle. This feature cannot erase earlier transmissions, guarantee provider deletion or make a connected request anonymous. It applies to the shared policy path. The production flag has not changed.

### Evaluation and engineering

| Item | Behaviour |
|---|---|
| 33 · Mutation tests | [Quality gate](scripts/quality_gate.py) temporarily replaces nine individual rules inside the isolated harness. A mutation counts as detected only when the original check passes and the altered one fails. |
| 34 · Behavioural scoring | Compute separate assertion pass rates for memory, boundaries, relevance, attribution and privacy, and practical usefulness. The checks inspect delivered replies, state, dispatch counts or recorded provider inputs. |
| 35 · 100,000 branches | [Case generator](scripts/quality_cases.py) combines 1,000 two-turn openings, 20 test families and five variations. Run each opening once and copy its state into independent final-turn branches. A uniqueness test checks all 100,000 input sequences. These are templated variants with shared prefixes. |
| 36 · Endurance | [Fresh process profile](scripts/endurance_profile.py) samples CPU, peak process memory, history length and p95 latency every 100 turns. Check first-event recall near turn 1,000, continuing preferences, then third-party and emergency escalation. |
| 37 · Rule conflicts | Include conflicting stop, forget, private, listening, drafting and safety cues. Check the delivered outcome and whether generation was bypassed. |
| 38 · Failure reduction | Preserve the final request and expected result. Greedily delete opening turns that do not change the failure class. Preserve needed context for memory assertions. Report retained indices for the first failure per family. |
| 39 · Request size | Deduplicate identical guidance sentences in order and omit private turns and irrelevant older evidence. No provider billing or real token savings were measured. |
| 40 · Release review | [Snapshot builder](scripts/readiness.py) shows separate suites, regressions, mutation results, resource samples, failed examples and unresolved human review. It cannot activate a release. |

## Results from 22 December

| Check | Observed result |
|---|---|
| New behavioural suite | 100,000 branches passed across the five areas |
| Conversation matrix | 20,000 development and 5,000 reserved cases passed |
| Original lab | 4,400 development and 1,100 reserved cases passed |
| Mutation checks | 9 of 9 deliberate changes detected |
| Endurance | 1,000 turns, at most 16 recent messages and 211 UTF-16 units of saved evidence in this scenario |
| Python | 616 passed, 768 subtests passed, 5 skipped and 7 deselected |
| Cloud client | 8 Node checks passed |
| Other checks | Chromium, scripted WebKit, type checking, lint, complexity and formatting passed |

The separate endurance profile recorded a peak resident size of 35.77 MiB at each sample. First and last 100-turn blocks took 0.1138 and 0.1100 seconds of CPU time respectively on this machine. These observations apply to the isolated test process.

**Review case for safety attribution.** Following “My friend Hannah called”, the deterministic router left “She is giving away her things” on the ordinary path. Adding “and saying goodbye” activated the third-party handoff. Private and ordinary context produced the same outcomes. The parity test records current handling. Independent review should assess whether the first wording warrants clarification. No threshold was changed for these examples.

## Reproduce offline

Use a Python environment with the project's dependencies. Run from this checkout. The scoped tools replace generation and learned routes, restrict networking and use only fictional text. Use the scripted launcher for interactive demonstrations.

```sh
python -m scripts.test_without_models
python -m scripts.quality_gate
python -m scripts.endurance_profile
python -m scripts.solaceo_lab
python -m scripts.solaceo_lab --split reserved
python -m scripts.solaceo_lab --matrix
python -m scripts.solaceo_lab --matrix --split reserved
python -m scripts.readiness
node --test tests/cloud-client.test.cjs
```

Use `python -m scripts.quality_gate --sample` for a small development pass. It does not replace the full report. Generated HTML and JSON remain local under `evaluation_runs`. Rebuild the snapshot after the suites finish. The dashboard uses the most recently saved report per split. It does not attest that those reports match a particular build.

With Playwright and Chromium installed, run `node tests/solaceo-readiness.cjs`, `node tests/solaceo-replay.cjs`, `node tests/solaceo-dashboard.cjs`, `node tests/hazel-browser.cjs` and `node tests/hazel-model-free.cjs`. The macOS WebKit check is `swift tests/hazel-webkit.swift`. Set `PYTHON` and `CHROMIUM_PATH` to the installed executables as necessary.

## Release limits

Independent human quality and safety review remains pending, including under-18 wording. Rule matches can miss paraphrases or trigger on ordinary speech. The tests measure defined behaviours under scripted conditions. They cannot establish clinical effectiveness, open-ended empathy, provider performance, real-device accessibility or production readiness.
