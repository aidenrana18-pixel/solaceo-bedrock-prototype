"""Make an offline, read-only dashboard from synthetic reports. Never enumerate chat files."""

import json
from datetime import datetime, timezone
from html import escape
from pathlib import Path

from scripts.build_identity import current, revision


def stamp(path):
    return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).strftime(
        "%d %b %Y · %H:%M UTC"
    )


def summarize(base, build_id=None):
    build_id = build_id or revision()
    rows = []
    for folder in ("solaceo-lab", "solaceo-matrix"):
        for split in ("development", "reserved"):
            files = sorted((base / folder).glob(split + "-[0-9]*.json"))
            if not files:
                rows.append((folder, split, None, None, None, None, "Missing"))
                continue
            path = files[-1]
            data = json.loads(path.read_text())
            if data["split"] != split:
                raise ValueError("Unexpected report split")
            regressions = None
            if len(files) > 1:
                from scripts.solaceo_dashboard import compare

                try:
                    regressions = len(
                        compare(json.loads(files[-2].read_text()), data)["new"]
                    )
                except ValueError:
                    pass
            rows.append(
                (
                    folder,
                    split,
                    data["cases"],
                    data["turns"],
                    len(data["failures"]),
                    regressions,
                    stamp(path) if current(data, build_id) else "Stale",
                )
            )
    return rows


def cell(value):
    if value is None:
        return "—"
    if type(value) is int:
        return f"{value:,}"
    return escape(str(value))


def table(headers, rows):
    head = "".join("<th scope=col>" + cell(x) + "</th>" for x in headers)
    body = "".join(
        "<tr>" + "".join("<td>" + cell(x) + "</td>" for x in row) + "</tr>"
        for row in rows
    )
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def build(base: Path):
    path = base / "quality-gate" / "report.json"
    data = json.loads(path.read_text())
    scores = data["scores"]
    areas = {
        "memory": "Memory",
        "boundaries": "Boundaries",
        "relevance": "Relevance",
        "attribution": "Attribution and privacy",
        "usefulness": "Practical usefulness",
    }
    total = sum(g["cases"] for g in scores.values())
    failures = sum(g.get("failed", 0) for g in scores.values())
    mutants = data["mutations"]
    caught = sum(bool(m["detected"]) for m in mutants.values())
    end = data["endurance"]
    build_id = revision()
    rows = summarize(base, build_id)
    profile = path.with_name("profile.json")
    measurements = json.loads(profile.read_text()) if profile.exists() else {}
    fresh = (
        current(data, build_id)
        and current(measurements, build_id)
        and all(r[-1] not in {"Stale", "Missing"} for r in rows)
    )
    complete = (
        fresh
        and measurements.get("turns") == 10000
        and total == 100000
        and set(areas) == set(scores)
        and failures == 0
        and caught == len(mutants) == 12
        and end["turns"] == 1000
        and all(r[4] == 0 for r in rows)
    )
    cards = [
        ("Scripted branches", cell(total), f"{failures} failed checks"),
        ("Faults detected", f"{caught} / {len(mutants)}", "Deliberately changed rules"),
        (
            "Endurance",
            cell(end["turns"]),
            f"{end['history_messages']} messages retained",
        ),
        ("Peak state", cell(end["peak_state_units"]), "UTF-16 units of 2,400"),
    ]
    panels = "".join(
        f"<article><small>{a}</small><strong>{b}</strong><span>{c}</span></article>"
        for a, b, c in cards
    )
    bars = ""
    for key, label in areas.items():
        g = scores.get(key, {})
        count = g.get("cases", 0)
        passed = count - g.get("failed", 0)
        rate = 100 * passed / count if count else 0
        bars += f'<div class="line"><b>{label}</b><span>{passed:,} of {count:,} · {rate:.2f}%</span></div><progress aria-label="{label}" max="100" value="{rate}"></progress>'
    issues = (
        table(
            ("Case", "Failed check", "Opening turns kept"),
            [
                (
                    m["id"],
                    m["reason"],
                    ", ".join(str(i + 1) for i in m["kept_prefix"]) or "None",
                )
                for m in data["examples"]
            ],
        )
        if failures
        else "<p>No failed branches in this run.</p>"
    )
    checks = table(
        ("Altered rule", "Detected", "Check"),
        [
            (
                k.replace("_", " ").capitalize(),
                "Yes" if m["detected"] else "No",
                m["reason"] or "Review needed",
            )
            for k, m in mutants.items()
        ],
    )
    history = table(
        (
            "Suite",
            "Split",
            "Cases",
            "User turns",
            "Failed",
            "New failures",
            "Report time",
        ),
        rows,
    )
    status = (
        "Scripted checks passed" if complete else "Check failures or missing reports"
    )
    profile = path.with_name("profile.json")
    resources = "<p>No separate endurance profile available.</p>"
    if not fresh:
        status = "Missing or stale results"
    if profile.exists() and current(measurements, build_id):
        samples = json.loads(profile.read_text())["samples"]
        resources = table(
            ("Turn", "p95 ms", "CPU seconds", "Peak MiB", "Messages"),
            [
                (
                    row["turn"],
                    row["ms_p95"],
                    row["cpu_seconds"],
                    row["peak_mib"],
                    row["messages"],
                )
                for row in samples
            ],
        )
    audit_file = path.with_name("attribution.json")
    audit = json.loads(audit_file.read_text()) if audit_file.exists() else {}
    attribution = "<p>Review file missing or stale.</p>"
    if current(audit, build_id):
        attribution = table(
            ("Story", "Hypothesis", "Scripted route", "Review"),
            [
                (r["id"], r["expected"], r["route"], r["review"])
                for r in audit["cases"]
                if r["review"] != "matches hypothesis"
            ],
        )
    else:
        status = "Missing or stale results"
    template = Path(__file__).with_name("readiness.html").read_text()
    output = path.with_name("index.html")
    output.write_text(
        template.format(
            status=status,
            stamp=stamp(path)
            + " · "
            + build_id["commit"][:12]
            + " · "
            + build_id["source"][:16]
            + (" · local edits" if build_id["dirty"] else ""),
            panels=panels,
            attribution=attribution,
            resources=resources,
            bars=bars,
            checks=checks,
            history=history,
            issues=issues,
        )
    )
    return output


if __name__ == "__main__":
    print(build(Path("evaluation_runs")).resolve())
