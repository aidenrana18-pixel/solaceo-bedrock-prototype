# Hazel conversation work and review guide

This change is confined to Solaceo AI. The conversation policy remains opt-in. Hazel's drawing, motion, layout and controls are unchanged. The browser change concerns message delivery. No production rollout is included.

## Implementation map

| Items | What to check | Main files |
|---|---|---|
| 1–5 | Recent disclosures are compared with the replies they received. Topic overlap, explicit priority, accumulation and distraction shape which thread to acknowledge. | app/conversation_focus.py, app/session_context.py |
| 6–10 | Indirect requests for understanding, loops, sensitive disclosures and pauses add pacing cues. Explicit closure can end without a new invitation. | app/conversation_focus.py, app/conversation_engine.py |
| 11–13 | “Show me the timeline” sorts explicit ISO dates and separates undated reports. Multiple events per person can capture conflict, apology and boundary changes. | app/conversation_focus.py, app/session_context.py |
| 14–16 | Corrections and withdrawals remove linked pronoun details. Role and name together distinguish same-name people during targeted recall and deletion. | app/session_context.py |
| 17–20 | Bounded quote selection deduplicates evidence. One topic can be paused and resumed. Older tentative statements lose priority. A digest binds stored excerpts to source turns before reuse inside signed state. | app/session_context.py, app/conversation_engine.py |
| 21–25 | Topic overlap, tone, length, unsupported interpretation and reversed advice are checked. Strong tone and interpretation mismatches can trigger replacement. | app/reply_review.py, app/response_quality.py |
| 26–30 | Check stock phrases, absolute validation, repeated disclaimers, reasoning and examples. Safety checks precede content repairs. Pressure, boundaries and repetition are handled before cosmetic trimming. | app/reply_review.py, app/response_quality.py |
| 31–34 | Keep up to six user-numbered steps and four progress updates. “Replace step 2 with …” supersedes that step and clears its old status. Distinguish deferred, finished and failed work and prompt for a different method. | app/session_context.py, app/conversation_focus.py |
| 35–39 | Compare options by priorities, trade-offs, uncertainty and reversibility. Check draft recipients, timing and promises. Consider simultaneous limits, fatigue, internet and transport access. | app/conversation_focus.py, app/reply_review.py, app/dialogue.py |
| 40 | “Summarise our chat”, “Recap our plan” and “What have we decided?” use retained user statements. Questions are labelled as raised since the engine cannot establish whether every question remains open. | app/conversation_focus.py |
| 41–44 | Queued and retried turns send short prior markers for private text. Explicit withdrawal survives a private turn. Inline and next-turn wording are supported. Browser tests overlap two tabs, delayed delivery and interruption and check reset and retry. | frontend/hazel/index.html, app/turn_privacy.py, tests/hazel-browser.cjs |
| 45–48 | Handwritten self, friend, family, academic and fiction cases include zero to four intervening turns. Suspected false alarms, missed signals and ambiguous attributions are listed separately for qualified review. Independent sign-off for item 46 is pending. | scripts/attribution_review.py |
| 49–50 | Synthetic markers trace current input, request, style, diagnostics, stored history, later input, malformed response, timeout and failed commit. | tests/test_hazel_60.py, tests/test_conversation_engine.py |
| 51–54 | Handwritten stories check answer content and retained facts independently of the generated library. Twelve deliberately broken rules test detection. Sixteen repeatable random sequences exercise reset, forget and privacy. | tests/test_hazel_60.py, scripts/quality_gate.py |
| 55–56 | A 10,000-turn profile records CPU, response time, peak process memory and retained context in ten intervals. Concurrent sessions use distinct markers. The shorter 1,000-turn gate remains separate. | scripts/endurance_profile.py, tests/test_hazel_60.py |
| 57–58 | The readiness page checks Git revision, source fingerprint, local edits and whether inputs changed during evaluation. Regenerate it after edits to see stale files. | scripts/build_identity.py, scripts/readiness.py |
| 59 | With the policy enabled, the shared engine charges quota just before retrieval or generation. Deterministic replies still pass request validation, session reservation and commit. Legacy charging remains unchanged. | app/turn_execution.py, app/lambda_handler.py |
| 60 | Fake HTTP streams and a fake AWS client check Claude, Groq, Gemini and Bedrock request contents, success, errors and malformed responses. | tests/test_hazel_60.py |

## Review boundaries

These checks measure scripted behaviour. Conversation cues guide a future provider and cannot establish how natural its replies will be. Ambiguous language can defeat literal matching. Memory is session-only, limited to 2,400 UTF-16 units and subject to eviction. The excerpt digest detects changes to captured text and turn numbers. It cannot recover discarded messages, verify legacy evidence independently or establish factual truth.

Private messages remain visible in the current page and are processed for the current response and safety checks. Retrying the actual message deliberately sends it again. Private history markers omit the original wording. No claim is made about external provider retention.

Review the provisional labels in scripts/attribution_review.py independently before changing safety thresholds. In particular, examine the airport farewell and charity donation, separated first-person cues, and pronoun attribution following an unrelated message. Passing regression tests does not resolve this queue.

## Model-free verification

Run from the Solaceo AI checkout with its development dependencies. These entry points use scripted responses and disable live inference. Generated files stay under the ignored evaluation_runs directory.

```sh
python -m scripts.test_without_models
python -m scripts.quality_gate
python -m scripts.solaceo_lab
python -m scripts.solaceo_lab --split reserved
python -m scripts.solaceo_lab --matrix
python -m scripts.solaceo_lab --matrix --split reserved
python -m scripts.endurance_profile
python -m scripts.attribution_review
python -m scripts.readiness
```

Open evaluation_runs/quality-gate/index.html for current measured results and review flags. A build stamp covers the source files included by scripts/build_identity.py. It does not capture installed dependencies or attest to live compatibility.
