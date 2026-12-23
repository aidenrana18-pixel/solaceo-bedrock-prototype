# Solaceo AI • Hazel conversation update

22 December 2026 · Based on GitHub main at `ec8f598` · Local branch `codex/hazel-conversation-36`

The 36-item scope comes from the [handoff](SOLACEO_AI_HANDOFF_2026-12-22.md). These changes are for the shared conversation engine and its local developer lab. No deployment, account configuration, provider selection or production flag changed. The infrastructure default for the shared engine is still off. The separate website and Autonomous repositories are outside this change.

[Open the synthetic dashboard](evaluation_runs/solaceo-matrix/dashboard.html) · [Original lab](evaluation_runs/solaceo-lab/dashboard.html) · [Browser samples](evaluation_runs/solaceo-matrix/browser.json)

Reports are generated locally and excluded from Git. They can be recreated from the scripts below.

## Changes by item

| Items | Implementation |
|---|---|
| 1–4 | [Dialogue rules](app/dialogue.py) recognise coexisting feelings, the concern behind an earlier event, distinct relationship roles and an invitation to resume. [Session memory](app/session_context.py) keeps short user excerpts for concerns and open or resolved threads. |
| 5–8 | Separate direct requests, hypothetical situations and quoted or reported speech. Leave unclear references open. Give different guidance for everyday interests, frustration, achievement and loss. Urgent routing still runs first on the original input. |
| 9–11 | The shared voice guide includes examples of warmth, curiosity, honesty, patience, humour, restraint and boundaries. Good news receives proportionate recognition. Hesitant or embarrassed turns discourage advice and follow-up questions. |
| 12–15 | Evidence carries explicit, tentative, corrected or withdrawn status in diagnostics. Rank relevant older quotes, keep chronology and drop lower-ranked evidence when space runs out. Flag conflicting statements about the same subject without treating the newer one as true. Keep bounded checkpoints in the existing signed v2 session state. |
| 16–17 | Separate length and style feedback from questions and advice. A withdrawal matches names, explicit family or work aliases and adjacent references. Filter the related user sentences and discard earlier assistant wording that could paraphrase them. Commit that filtered history locally and in signed responses. Keep unrelated sentences. A request with a second task can continue without sending the withdrawal prefix. |
| 18–21 | Retain goals, barriers, resources and attempts. Guide planning toward one feasible step and compare decisions without choosing for the user. Keep the original draft request across a chain of revisions. Screen for direct consequential recommendations and suggestions that contradict time, privacy or cost limits. |
| 22–24 | Check for exclusivity, unsupported guarantees and claims of actions outside chat. Mask common contact strings, URLs, addresses and labelled credentials before ordinary retrieval and provider dispatch. Exclude matching extra memory. |
| 25–28 | Check handoff escalation through interruption, clear and later messages. Explicit age cues enable age-sensitive guidance and a narrow identifying-question guard. Preserve separate temporary sessions. A restored browser page reloads to avoid silently reopening old chat context. |
| 29–30 | [Synthetic matrix](scripts/solaceo_matrix.py) and [assertions](scripts/matrix_checks.py) cover 25,000 unique input sequences across eleven areas. Name, relationship, pronoun, spelling, wording, preference, punctuation and order variations share expected behaviours. Cases reach 250 turns. |
| 31–32 | The standalone dashboard includes replay for the latest report in each split. Filter by ID or area, page through the case list and scrub through individual turns. Inspect rules, preferences, evidence slots and scores, exclusion reasons, flags and checks. Changes compares case IDs and separates new, fixed and remaining failures. Incompatible libraries are excluded from matched comparisons. |
| 33–35 | [Browser workload](tests/hazel-resources.cjs) samples heap, task time, listeners, WebGL resources and available graphics timing. The chat announces complete replies and urgent messages, restores keyboard focus after reveal, skips background typing, blocks duplicate pending submissions and keeps manual retry on outages. The original CSS, squirrel, 3D scene and animation code remain intact. |
| 36 | [Adapter contract](app/provider.py) copies history before dispatch, forwards optional context, rejects malformed output and propagates failure without vendor fallback. Tests inject scripted adapters and simulate unavailable providers. |

## What the checks establish

The two suites exercise deterministic behaviour with fictional inputs. The lab blocks outbound sockets and substitutes generation, learned routing and retrieval. It deliberately supplies some poor replies. The replay is built from scripted cases only. Production chat does not write replay files.

The 25,000 cases comprise 3,000 emotional, 3,000 memory, 2,500 relationship, 2,500 language, 2,000 boundary, 2,000 practical, 4,000 safety and attribution, 2,000 privacy, 1,500 long, 1,500 contradiction and recovery, and 1,000 technical cases. The development and reserved splits have different opening stories and shared patterns. The first development pass found ten missed relationship cues involving a roommate and teacher. This prompted a vocabulary fix.

The browser workload uses intercepted replies, a 320-pixel viewport, reduced motion, 2× page zoom and fourfold CPU throttling in Chromium. It checks keyboard navigation, completed live regions and 250 deliveries. Samples from turns 25 to 250 held at 55 event listeners, 129 geometries, one texture and eight programs. The retained transcript adds DOM nodes as expected. Heap after garbage collection rose from about 5.43 MB to 5.46 MB. GPU timer queries returned no measurement on this setup. Task duration is a browser metric. These checks cannot rule out all leaks or substitute for physical-device and assistive-technology testing.

### Final scripted results

| Suite | Split | Cases | User turns | Failures | New failures vs prior matched run |
|---|---|---:|---:|---:|---:|
| solaceo-matrix | development | 20,000 | 123,120 | 0 | 0 |
| solaceo-matrix | reserved | 5,000 | 30,780 | 0 | 0 |
| solaceo-lab | development | 4,400 | 44,680 | 0 | 0 |
| solaceo-lab | reserved | 1,100 | 11,170 | 0 | 0 |

The scoped Python suite passed 593 tests and 765 subtests, with 5 skipped and 7 deselected. The eight Node cloud-client checks passed. Chromium browser, replay and scripted WebKit checks passed. Strict Python type checks, formatting and complexity checks passed.

## Model-free reproduction

Use a Python environment with the project's dependencies installed. Run commands from this checkout. The lab and test launcher force scripted operation. Do not run the connected launcher or unrestricted classifier tests.

```sh
python -m scripts.test_without_models
node --test tests/cloud-client.test.cjs
python -m scripts.solaceo_lab
python -m scripts.solaceo_lab --split reserved
python -m scripts.solaceo_lab --matrix
python -m scripts.solaceo_lab --matrix --split reserved
python -m scripts.solaceo_dashboard --directory evaluation_runs/solaceo-matrix
```

For a matched gate, supply the earlier and later JSON paths from the same split to `python -m scripts.solaceo_dashboard --compare BEFORE AFTER`. It returns a failure on new regressions even if a different case recovered. Each lab run independently fails on any failed scenario.

With Playwright available to Node, set `CHROMIUM_PATH` to an installed Chromium executable and `PYTHON` to the interpreter with the project dependencies. Run `node tests/hazel-browser.cjs`, `node tests/hazel-model-free.cjs`, `node tests/hazel-resources.cjs`, `node tests/solaceo-dashboard.cjs` and `node tests/solaceo-replay.cjs`. On macOS run `swift tests/hazel-webkit.swift` for the scripted WebKit smoke test.

## Release limits and human review

**Independent review is pending.** These rules recognise limited patterns. A passing instruction check establishes which guidance was supplied. It cannot show how a live model would respond. No paid or local model ran. The Claude adapter has no new live validation.

- Check mixed feelings, ordinary conversation, loss, user corrections and decisions for naturalness, proportionality, accuracy and respect for choice.
- For an explicit under-18 disclosure, check language, privacy, absence of secrecy or dependence, and suitable support from a safe trusted adult when appropriate. Contrast with quoted ages, hypothetical cases and durations. Review unsafe-home scenarios separately. Confirm that urgent routing always takes priority. Have a qualified independent reviewer record the case, turn, decision, concern and required fix before release.
- Review changing and overlapping risks, including a safety message arriving before an ordinary reply finishes. Verify that no reply implies outside action or continued monitoring.
- Review targeting mistakes in both directions. Aliases and pronouns can be ambiguous. A withdrawal changes future context and cannot erase the visible transcript, previous transmissions or independent records. Safety processing sees original input before ordinary filtering. The filters cannot identify all sensitive content.
- Check real screen-reader announcements, focus and performance on representative hardware. No automatic deployment or scheduling follows from these checks.
