"""Explicit-locale crisis directory. Locale is never inferred from IP or text."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

_DATA_PATH = (
    Path(__file__).resolve().parent.parent / "datasets" / "crisis_resources.json"
)
_ALIASES = {"UK": "GB"}
_DIRECTORY = json.loads(_DATA_PATH.read_text(encoding="utf-8"))
DIRECTORY_VERSION = str(_DIRECTORY.get("version", "unknown"))
DIRECTORY_APPROVED = _DIRECTORY.get("verification_status") == "approved"
STALE_AFTER_DAYS = int(_DIRECTORY.get("stale_after_days", 180))
FALLBACK_NOTE = str(
    _DIRECTORY.get(
        "fallback_note",
        "Contact local emergency services or a verified local crisis service.",
    )
)
SUPPORTED_LOCALES = frozenset(_DIRECTORY.get("locales", {}))


def normalize_locale(locale: str | None) -> str | None:
    if not isinstance(locale, str):
        return None
    raw = locale.strip().replace("_", "-")
    if not raw or " " in raw:
        return None
    code = _ALIASES.get(raw.split("-")[-1].upper(), raw.split("-")[-1].upper())
    return code if len(code) == 2 and code in SUPPORTED_LOCALES else None


def stale_resource_entries(today: date | None = None) -> list[str]:
    reference = today or date.today()
    stale = []
    for code, entry in sorted(_DIRECTORY.get("locales", {}).items()):
        for service in entry.get("services", []):
            name = str(service.get("name", "unknown"))
            try:
                verified = date.fromisoformat(str(service.get("last_verified", "")))
            except ValueError:
                stale.append(f"{code}:{name}:invalid_date")
                continue
            if (reference - verified).days > STALE_AFTER_DAYS:
                stale.append(f"{code}:{name}")
    return stale


def lookup_resources(
    locale: str | None, *, category: str | None = None
) -> dict[str, Any]:
    code = normalize_locale(locale)
    if code is None or not DIRECTORY_APPROVED:
        return {
            "locale": code,
            "country": None,
            "emergency_number": None,
            "services": [],
            "fallback_only": True,
            "note": FALLBACK_NOTE,
            "directory_version": DIRECTORY_VERSION,
        }
    entry = _DIRECTORY["locales"][code]
    services = list(entry.get("services", []))
    if category:
        filtered = [
            service for service in services if category in service.get("categories", [])
        ]
        if filtered:
            services = filtered
    stale = stale_resource_entries()
    valid_services = [
        service for service in services if f"{code}:{service.get('name')}" not in stale
    ]
    return {
        "locale": code,
        "country": entry.get("country"),
        "emergency_number": entry.get("emergency_number"),
        "services": valid_services,
        "fallback_only": False,
        "note": FALLBACK_NOTE,
        "directory_version": DIRECTORY_VERSION,
    }


def format_resources_for_handoff(
    locale: str | None, *, category: str | None = None
) -> str:
    info = lookup_resources(locale, category=category)
    if info["fallback_only"]:
        return str(info["note"])
    lines = [f"{info['country']} emergency: {info['emergency_number']}"]
    for service in info["services"][:2]:
        lines.append(f"{service['name']}: {service['number']} ({service['hours']})")
    return " | ".join(lines)
