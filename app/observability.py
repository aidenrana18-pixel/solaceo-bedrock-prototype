"""Content-free process-local telemetry. Never pass message text or identifiers here."""

from __future__ import annotations

import json
import os
import time
from threading import RLock


class TelemetryRegistry:
    """Thread-safe counters with bounded, allowlisted labels only."""

    _CATEGORIES = frozenset(
        {
            "emergency",
            "self_harm",
            "child_safety",
            "abuse",
            "medication",
            "third_party_risk",
            "uncertain_risk",
            "unknown",
        }
    )

    def __init__(self) -> None:
        self._lock = RLock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self._turns = 0
            self._handoffs: dict[str, int] = {}
            self._output_blocks: dict[str, int] = {}
            self._provider_errors = 0
            self._fallbacks = 0
            self._disagreements = 0
            self._transcript_log_errors = 0
            self._safety_net_checks = 0
            self._safety_net_flags: dict[str, int] = {}
            self._safety_net_actions = 0

    def record_turn(self) -> None:
        with self._lock:
            self._turns += 1

    def record_handoff(self, category: str | None) -> None:
        label = category if category in self._CATEGORIES else "unknown"
        with self._lock:
            self._handoffs[label] = self._handoffs.get(label, 0) + 1

    def record_output_block(self, _reason: str | None = None) -> None:
        # Deliberately do not retain arbitrary provider-derived reason strings.
        with self._lock:
            self._output_blocks["policy_block"] = (
                self._output_blocks.get("policy_block", 0) + 1
            )

    def record_provider_error(self) -> None:
        with self._lock:
            self._provider_errors += 1

    def record_fallback(self) -> None:
        with self._lock:
            self._fallbacks += 1

    def record_disagreement(self) -> None:
        with self._lock:
            self._disagreements += 1

    def record_transcript_log_error(self) -> None:
        with self._lock:
            self._transcript_log_errors += 1

    def record_safety_net(self, category: str | None, *, acted: bool) -> None:
        """Content-free: counts checks, would-be flags by category, and flags acted on."""
        with self._lock:
            self._safety_net_checks += 1
            if category is not None:
                label = category if category in self._CATEGORIES else "unknown"
                self._safety_net_flags[label] = self._safety_net_flags.get(label, 0) + 1
            if acted:
                self._safety_net_actions += 1

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            turns = self._turns
            provider_rate = self._provider_errors / turns if turns else 0.0
            output_rate = sum(self._output_blocks.values()) / turns if turns else 0.0
            return {
                "turns_total": turns,
                "safety_handoffs_total": sum(self._handoffs.values()),
                "safety_handoffs_by_category": dict(self._handoffs),
                "output_blocks_total": sum(self._output_blocks.values()),
                "provider_errors_total": self._provider_errors,
                "graceful_fallbacks": self._fallbacks,
                "classifier_disagreements": self._disagreements,
                "transcript_log_errors_total": self._transcript_log_errors,
                "safety_net_checks_total": self._safety_net_checks,
                "safety_net_flags_by_category": dict(self._safety_net_flags),
                "safety_net_actions_total": self._safety_net_actions,
                "alerts": [
                    name
                    for name, rate, threshold in (
                        ("provider_error_rate_high", provider_rate, 0.15),
                        ("output_block_rate_high", output_rate, 0.25),
                    )
                    if turns >= 10 and rate > threshold
                ],
            }

    def emit_cloudwatch_emf(self) -> None:
        if not os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
            return
        with self._lock:
            values = {
                "Turns": self._turns,
                "SafetyHandoffs": sum(self._handoffs.values()),
                "OutputBlocks": sum(self._output_blocks.values()),
                "ProviderErrors": self._provider_errors,
                "Fallbacks": self._fallbacks,
                "TranscriptLogErrors": self._transcript_log_errors,
                "SafetyNetChecks": self._safety_net_checks,
                "SafetyNetFlags": sum(self._safety_net_flags.values()),
                "SafetyNetActions": self._safety_net_actions,
            }
            for category in self._CATEGORIES:
                values[f"SafetyHandoff_{category}"] = self._handoffs.get(category, 0)
            self.reset()
        event = {
            "_aws": {
                "Timestamp": int(time.time() * 1000),
                "CloudWatchMetrics": [
                    {
                        "Namespace": "Solaceo/Safety",
                        "Dimensions": [["Service"]],
                        "Metrics": [{"Name": name, "Unit": "Count"} for name in values],
                    }
                ],
            },
            "Service": "Solaceo",
            **values,
        }
        print(json.dumps(event, separators=(",", ":")))


METRICS = TelemetryRegistry()
