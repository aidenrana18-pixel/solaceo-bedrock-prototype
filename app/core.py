"""Single-turn application policy boundary for the isolated prototype."""
from .safety_policy import assess_message
from .safety import guard_output
from .provider import generate
from .input_validation import normalize_message


def reply(user_text: str) -> str:
    try:
        message = normalize_message(user_text)
    except ValueError:
        return "Please send a non-empty message as text."
    assessment = assess_message(message)
    if assessment.blocks_generation:
        return assessment.response or "I want to check your immediate safety before continuing."
    # Only an explicit allow_model decision can reach external model inference.
    return guard_output(generate(message))
