"""Run the Python regression suite with learned routes stubbed and network limited to loopback."""

import os
import sys
from unittest.mock import patch

import pytest


def local_only(event: str, args: tuple) -> None:
    if (
        event == "socket.connect"
        and isinstance(args[1], tuple)
        and args[1][0] not in {"127.0.0.1", "::1", "localhost"}
    ):
        raise RuntimeError("External connections are disabled for this run")


if __name__ == "__main__":
    sys.addaudithook(local_only)
    os.environ.update(
        SOLACEO_PERSONA_ENGINE="off",
        SOLACEO_SAFETY_NET_DIR="",
        SOLACEO_CONVERSATION_POLICY="0",
        SOLACEO_ALLOW_MODEL_INFERENCE="0",
        SOLACEO_ALLOW_VOICE_INFERENCE="0",
    )
    with (
        patch("app.safety.model_route", return_value=None),
        patch("app.safety_pipeline.DEFAULT_PIPELINE.safety_net.get", return_value=None),
        patch("app.persona_state.model_signal", return_value=(None, 0.0)),
    ):
        raise SystemExit(
            pytest.main(
                [
                    "-q",
                    "--tb=short",
                    "tests",
                    "--ignore=tests/test_safety_model.py",
                    "--deselect=tests/test_persona_state.py::MoodClassifierTests",
                ]
            )
        )
