"""Deterministic, optional self-reflection utilities for the Solaceo prototype.

These helpers do not diagnose, score risk, call a model, or persist user input.
They are product affordances, not treatment or clinical interventions.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Feature:
    key: str
    title: str
    description: str


FEATURES = (
    Feature(
        "check_in",
        "Quick check-in",
        "Name what is present without scoring or judging it.",
    ),
    Feature(
        "grounding", "Five-senses grounding", "A short optional orientation exercise."
    ),
    Feature(
        "journal", "Guided reflection", "A single prompt to help organize thoughts."
    ),
    Feature(
        "intention",
        "Conversation intention",
        "Choose what would make this conversation useful.",
    ),
    Feature(
        "wrap_up",
        "Gentle wrap-up",
        "Identify one takeaway or next step before leaving.",
    ),
)


def feature_catalog() -> tuple[Feature, ...]:
    """Return immutable feature metadata for a client to render."""
    return FEATURES


def quick_check_in() -> dict[str, object]:
    """Offer neutral labels; deliberately no mood score or inferred diagnosis."""
    return {
        "prompt": "What would you like to check in about?",
        "choices": (
            "What is happening",
            "What I need right now",
            "Something practical",
            "I am not sure yet",
        ),
        "skippable": True,
    }


def grounding_exercise() -> tuple[str, ...]:
    """Offer a non-clinical sensory orientation exercise with no breath instructions."""
    return (
        "Pause if you want to. You can stop at any point.",
        "Notice five things you can see.",
        "Notice four things you can physically feel, such as your feet on the floor.",
        "Notice three sounds.",
        "Notice two scents, or two things you can smell nearby.",
        "Notice one taste, or one neutral sensation in your mouth.",
        "Look around and name where you are and what you are doing next.",
    )


def reflection_prompt(topic: str = "open") -> str:
    prompts = {
        "open": "What feels most important to put into words right now?",
        "event": "What happened, in the order you remember it?",
        "decision": "What are the options you can see, and what matters most in this decision?",
        "relationship": "What did you observe directly, and what remains uncertain?",
        "practical": "What is the smallest concrete part you could address first?",
    }
    if not isinstance(topic, str):
        raise ValueError("topic must be text")
    key = topic.strip().lower()
    if key not in prompts:
        raise ValueError("Unknown reflection topic")
    return prompts[key]


def conversation_intention() -> dict[str, object]:
    return {
        "prompt": "What would make this conversation useful?",
        "choices": (
            "Be heard",
            "Sort through a situation",
            "Explore options",
            "Work out a practical next step",
        ),
        "skippable": True,
    }


def session_wrap_up() -> dict[str, object]:
    return {
        "prompts": (
            "What is one thing you want to remember from this conversation?",
            "Is there one small next step you choose to take?",
            "Would you rather stop here or continue later?",
        ),
        "optional": True,
        "persisted": False,
    }
