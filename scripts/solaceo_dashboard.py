"""Build a self-contained, read-only report from synthetic lab summaries."""

import json
from pathlib import Path


def build(directory: Path) -> Path:
    files = [
        p
        for split in ("development", "reserved")
        for p in sorted(directory.glob(f"{split}-[0-9]*.json"))[-20:]
    ]
    runs = [json.loads(p.read_text()) for p in files]
    if not runs or any(r.get("version") != 1 for r in runs):
        raise ValueError("Expected version 1 lab results")
    template = Path(__file__).with_name("solaceo_dashboard.html").read_text()
    data = json.dumps(
        sorted(runs, key=lambda row: row["created"], reverse=True),
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    target = directory / "dashboard.html"
    target.write_text(template.replace("/*RUNS*/[]", data))
    return target


if __name__ == "__main__":
    print(build(Path("evaluation_runs/solaceo-lab")).resolve())
