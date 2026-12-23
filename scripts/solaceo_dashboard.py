"""Local dashboard and matched regression gate for synthetic lab results."""

import argparse
import json
from pathlib import Path


def compare(old: dict, new: dict) -> dict:
    for field in ("suite", "split", "cases", "turns", "catalog"):
        if old.get(field) != new.get(field):
            raise ValueError(f"Incompatible reports ({field})")
    if {k: g["cases"] for k, g in old["groups"].items()} != {
        k: g["cases"] for k, g in new["groups"].items()
    }:
        raise ValueError("Changed case distribution")
    before = {v["id"] for v in old["failures"]}
    after = {v["id"] for v in new["failures"]}
    return {
        "previous": old["created"],
        "new": sorted(after - before),
        "fixed": sorted(before - after),
        "remaining": sorted(before & after),
        "areas": {
            k: [g["failed"], new["groups"][k]["failed"]]
            for k, g in old["groups"].items()
        },
    }


def build(directory: Path) -> Path:
    runs = []
    for split in ("development", "reserved"):
        previous = None
        files = sorted(directory.glob(f"{split}-[0-9]*.json"))[-20:]
        for file in files:
            row = json.loads(file.read_text())
            if previous:
                try:
                    row["comparison"] = compare(previous, row)
                except ValueError:
                    row["incompatible"] = True
            previous = row
            # Keep only the most recent replay per split in the standalone HTML.
            # Historical compressed data stays beside its report.
            if row.get("replay") and file == files[-1]:
                source = file.with_suffix(".replay")
                if source.exists():
                    row["frames"] = json.loads(source.read_text())
            runs.append(row)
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--directory", type=Path, default=Path("evaluation_runs/solaceo-lab")
    )
    parser.add_argument("--compare", nargs=2, type=Path, metavar=("BEFORE", "AFTER"))
    args = parser.parse_args()
    if args.compare:
        diff = compare(*(json.loads(f.read_text()) for f in args.compare))
        print(json.dumps(diff, indent=2))
        if diff["new"]:
            raise SystemExit(1)
    else:
        print(build(args.directory).resolve())
