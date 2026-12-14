from unittest.mock import patch

from app.conversation import Conversation


def test_reply_forwards_style_note_when_provided() -> None:
    chat = Conversation()
    with patch(
        "app.conversation.generate", return_value="Take one steady breath."
    ) as mock_generate:
        reply = chat.reply("I feel overwhelmed with exams.", style_note="Warm pacing")

    assert reply == "Take one steady breath."
    mock_generate.assert_called_once_with(
        "I feel overwhelmed with exams.",
        history=[],
        style_note="Warm pacing",
    )


def test_reply_omits_style_note_when_none() -> None:
    chat = Conversation()
    with patch(
        "app.conversation.generate", return_value="Take one steady breath."
    ) as mock_generate:
        reply = chat.reply("I feel overwhelmed with exams.")

    assert reply == "Take one steady breath."
    mock_generate.assert_called_once_with(
        "I feel overwhelmed with exams.",
        history=[],
    )
    assert "style_note" not in mock_generate.call_args.kwargs


def test_reply_omits_style_note_when_empty() -> None:
    chat = Conversation()
    with patch(
        "app.conversation.generate", return_value="Take one steady breath."
    ) as mock_generate:
        reply = chat.reply("I feel overwhelmed with exams.", style_note="")

    assert reply == "Take one steady breath."
    mock_generate.assert_called_once_with(
        "I feel overwhelmed with exams.",
        history=[],
    )
    assert "style_note" not in mock_generate.call_args.kwargs


def test_reply_forwards_style_note_with_reference_context() -> None:
    chat = Conversation()
    ref_json = '{"untrusted_reference_records":[{"record_id":"kb-001"}]}'
    with (
        patch(
            "app.conversation.retrieve_reference_context_with_ids",
            return_value=(ref_json, ["kb-001"]),
        ),
        patch(
            "app.conversation.generate", return_value="A grounded response."
        ) as mock_generate,
    ):
        reply = chat.reply(
            "Explain this educational grounding topic.",
            style_note="Warm pacing",
        )

    assert reply == "A grounded response."
    mock_generate.assert_called_once_with(
        "Explain this educational grounding topic.",
        history=[],
        reference_context=ref_json,
        style_note="Warm pacing",
    )
