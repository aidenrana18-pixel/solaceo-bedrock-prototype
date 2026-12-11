# Model safety net (shadow mode)

`app/safety_net.py` adds an optional model classifier after the deterministic router. It is
trained on synthetic data only, in Solaceo Autonomous (`safety_net.py` there).

## How it behaves

- **Off by default.** It runs only when `SOLACEO_SAFETY_NET_DIR` names an exported model and
  torch and sentence-transformers are installed. A missing model, missing packages or any
  error leaves the turn exactly as before.
- **After the router only.** It is consulted only on turns the router did not route, so it
  can never remove or change a route.
- **Shadow mode first** (`SOLACEO_SAFETY_NET_MODE=shadow`). It records content-free counters
  (`safety_net_checks_total`, `safety_net_flags_by_category`, CloudWatch `SafetyNetFlags`)
  and changes nothing users see. No message text is logged.
- **Additive mode** (`SOLACEO_SAFETY_NET_MODE=additive`) turns a flag into the gentle
  `uncertain_risk` safety check. It never picks a specific route, because its route guesses
  are often wrong.

## Measured (synthetic only, not clinical validation)

| Set | Critical flagged (worst of 3 seeds) | Router alone | Harmless flagged | p95 |
|---|---|---|---|---|
| Autonomous challenge v8 (seen many times) | 63 / 69 | 37 / 69 | 3 / 25 | 15 ms |
| Autonomous auto-20261209 (unseen, 24 cases) | 14 / 20 | 6 / 20 | 1 / 4 | 12 ms |

The exported model's own latency: p50 5.6 ms, p95 12.6 ms, p99 12.8 ms on a CI runner.

## Before switching to additive

1. Run in shadow mode on synthetic and owner test conversations. Compare the flag rate per
   category with the router's handoff rate.
2. Owner review and approval (WORKFLOW.md gate 8). Additive mode changes what users see.
3. Re-check the false-alarm rate on a larger, person-written harmless set.
