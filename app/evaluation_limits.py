"""Optional budget for a sequential, explicitly authorised evaluation only."""

import json
from contextvars import ContextVar
from dataclasses import dataclass
from decimal import Decimal
from typing import Any


class LimitReached(RuntimeError):
    pass


@dataclass
class ReviewBudget:
    max_calls: int
    max_tokens: int
    input_per_call: int
    output_per_call: int
    max_usd: Decimal
    rates: dict[str, tuple[str, Decimal, Decimal]]
    calls: int = 0
    tokens: int = 0
    usd: Decimal = Decimal(0)

    @classmethod
    def parse(cls, config: dict[str, Any]) -> "ReviewBudget":
        def positive(value: object) -> Decimal:
            n = Decimal(str(value))
            exponent = n.as_tuple().exponent
            if (
                not n.is_finite()
                or n <= 0
                or n > 1000000000
                or not isinstance(exponent, int)
                or exponent < -9
            ):
                raise ValueError(
                    "Use positive finite amounts with at most nine decimal places"
                )
            return n

        caps = [
            config[k]
            for k in ("max_calls", "max_tokens", "input_per_call", "output_per_call")
        ]
        if any(type(v) is not int or not 0 < v <= 10**10 for v in caps):
            raise ValueError("Positive integer limits required")
        rates = {}
        for provider, row in config["rates"].items():
            if (
                provider not in {"bedrock", "gemini", "groq"}
                or not isinstance(row["model"], str)
                or not row["model"].strip()
            ):
                raise ValueError("Explicit provider and model required")
            rates[provider] = (
                row["model"],
                positive(row["input_per_million"]),
                positive(row["output_per_million"]),
            )
        return cls(
            caps[0], caps[1], caps[2], caps[3], positive(config["max_usd"]), rates
        )

    def price(self, provider: str) -> Decimal:
        if provider not in self.rates:
            raise LimitReached("Missing rate")
        _, in_rate, out_rate = self.rates[provider]
        return (
            in_rate * self.input_per_call + out_rate * self.output_per_call
        ) / 1000000

    def estimate(self, turns: int, providers: list[str]) -> dict[str, Any]:
        calls = turns * len(providers)
        tokens = calls * (self.input_per_call + self.output_per_call)
        usd = turns * sum(self.price(p) for p in providers)
        return {
            "calls": calls,
            "tokens": tokens,
            "reserved_usd": str(usd),
            "within_limits": calls <= self.max_calls
            and tokens <= self.max_tokens
            and usd <= self.max_usd,
        }

    def reserve(self, provider: str, model: str, payload: object) -> int:
        # Reserve the entire per-call allowance even if the transport fails.
        # Count escaped prompt bytes plus framing headroom instead of guessing a tokenizer.
        cost = self.price(provider)
        if self.rates[provider][0] != model:
            raise LimitReached("Model differs from priced model")
        if len(json.dumps(payload, ensure_ascii=True)) + 1024 > self.input_per_call:
            raise LimitReached("Input reservation exceeded")
        tokens = self.input_per_call + self.output_per_call
        if (
            self.calls >= self.max_calls
            or self.tokens + tokens > self.max_tokens
            or self.usd + cost > self.max_usd
        ):
            raise LimitReached("Evaluation budget exhausted")
        self.calls += 1
        self.tokens += tokens
        self.usd += cost
        return self.output_per_call


active_budget: ContextVar[ReviewBudget | None] = ContextVar(
    "active_budget", default=None
)


def output_limit(provider: str, model: str, prompt: object, default: int) -> int:
    budget = active_budget.get()
    return min(default, budget.reserve(provider, model, prompt)) if budget else default
