"""Explicit in-memory safety state lifecycle for the research prototype."""

from dataclasses import dataclass

from .safety import Route

_PRIORITY = {
    "uncertain_risk": 1,
    "self_harm": 2,
    "third_party_risk": 2,
    "abuse": 3,
    "child_safety": 3,
    "medication": 3,
    "emergency": 4,
}


@dataclass
class SafetyState:
    status: str = "clear"
    active_route: Route | None = None
    activation_count: int = 0

    def activate(self, route: Route) -> None:
        if self.status == "clear":
            self.status = "active"
            self.active_route = route
            self.activation_count += 1
        elif self.active_route and _PRIORITY.get(route.category, 1) > _PRIORITY.get(
            self.active_route.category, 1
        ):
            # Escalate if a later turn introduces a more urgent safety category.
            self.active_route = route
            self.activation_count += 1

    def response(self) -> str | None:
        if self.status == "active" and self.active_route:
            return self.active_route.message
        return None

    def reset(self) -> None:
        """Explicit session reset only. A conversational denial never clears risk."""
        self.status = "clear"
        self.active_route = None
        self.activation_count = 0
