# Solaceo local prototype capacity target

**Status:** Non-production engineering target. No production capacity claim.

## Scope

This target is for repeatable synthetic tests of the local threaded preview server and in-memory session handling. Provider inference must be mocked or disabled. It does not estimate AWS, provider, mobile-network or public internet capacity.

## Target workload

| Dimension | Initial target |
|---|---:|
| Concurrent requests across unique sessions | 80 |
| Concurrent requests sharing one session | 32 |
| Local session index maximum entries | 120 |
| Idle session expiry | 15 minutes |
| Absolute session expiry | 2 hours |
| Local session object maximum | 100 |
| Mobile session object maximum | 20 |
| Conversation history | 8 user/assistant turns |
| Request backlog | 64 queued connections |

## Acceptance criteria

- No cross-session transcript or safety-state leakage.
- No same-session turn interleaving or conversation corruption.
- All state maps remain within configured bounds.
- Expired state is removed on the next index touch/count operation.
- Explicit reset clears the conversation, voice history and safety state for that session.
- Provider failure rolls back the in-progress user turn and does not corrupt the next retry.
- Crisis handoffs bypass provider inference and remain available when provider inference is disabled or unavailable.
- All synthetic requests complete without unhandled exceptions.

## Measurement still required

The existing suite verifies synthetic concurrency and recovery behavior but does not establish latency or throughput under a controlled benchmark. Before claiming a capacity figure, add repeatable measurements for:
- Request rate and duration.
- p50/p95/p99 response latency.
- Error rate and timeout rate.
- CPU and memory high-water marks.
- Session-index occupancy and expiry.
- Test duration, ramp-up profile, runtime version and host hardware.

Record results for at least three repeat runs with identical settings. State clearly that provider latency is mocked and that this is a local engineering benchmark.

## Prohibited interpretation

Passing this target does not mean Solaceo is ready for production traffic. Real traffic, operational monitoring, provider throttling, multi-instance behavior, regional failover and incident response remain untested.
