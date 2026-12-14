from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_mobile_html_sync_is_current_and_injects_runtime_options() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/sync_mobile_html.py", "--check"],
        cwd=ROOT,
        capture_output=True,
        check=False,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    generated = (ROOT / "mobile" / "ui" / "solaceoAppHtml.ts").read_text(
        encoding="utf-8"
    )
    assert "window.__SOLACEO_RUNTIME__" in generated
    assert "previewToken" in generated
    assert "viewport-fit=cover" in generated
    assert "embedded-mobile #external-switcher" in generated
    assert "env(safe-area-inset-top)" in generated
