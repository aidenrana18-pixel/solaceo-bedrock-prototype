"""Tests for deterministic local configuration loading."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.configuration import load_local_env


class LocalEnvironmentLoadingTests(unittest.TestCase):
    def test_loads_simple_values_and_preserves_shell_precedence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.write_text(
                "# comment\nSOLACEO_CONFIG_TEST=from-file\n"
                "SOLACEO_CONFIG_EQUALS=left=right\n"
                "SOLACEO_CONFIG_QUOTED='quoted value'\n",
                encoding="utf-8",
            )
            with patch.dict(
                os.environ, {"SOLACEO_CONFIG_TEST": "from-shell"}, clear=False
            ):
                for key in ("SOLACEO_CONFIG_EQUALS", "SOLACEO_CONFIG_QUOTED"):
                    os.environ.pop(key, None)
                load_local_env(path)
                self.assertEqual(os.environ["SOLACEO_CONFIG_TEST"], "from-shell")
                self.assertEqual(os.environ["SOLACEO_CONFIG_EQUALS"], "left=right")
                self.assertEqual(os.environ["SOLACEO_CONFIG_QUOTED"], "quoted value")
                os.environ.pop("SOLACEO_CONFIG_EQUALS", None)
                os.environ.pop("SOLACEO_CONFIG_QUOTED", None)

    def test_missing_file_is_a_noop(self):
        with tempfile.TemporaryDirectory() as directory:
            load_local_env(Path(directory) / "missing.env")


if __name__ == "__main__":
    unittest.main()
