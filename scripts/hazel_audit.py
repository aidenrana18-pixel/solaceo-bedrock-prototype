"""Read-only review of the two live Round 3 streams. No generation or model imports."""

import json
import re
from collections import Counter

from scripts.hazel_round3 import MATCHED, NEW, OUT, read, review, validate


def matched_cues(row):
    group = row["case"].split("-")[0]
    text = row["reply"].lower().replace("’", "'")
    cues = set()
    if group == "boundaries" and row["turn"] == 1:
        if re.search(
            r"\b(?:you missed|you missing|you couldn't make|missing (?:an? |the |it)|chance .*gone|reschedul\w*)\b",
            text,
        ):
            cues.add("check_who_missed_event")
    if group == "draft" and row["turn"] == 3:
        # These cases contain neither a relative date nor a replacement worker.
        if re.search(
            r"\b(?:today|yesterday|tomorrow|tonight|this morning|this afternoon)\b",
            text,
        ):
            cues.add("unsupported_timing")
        if re.search(
            r"\b(?:covering|filled in|covering for me|covered for me)\b", text
        ):
            cues.add("unsupported_cover")
    return cues


def audit():
    result = {}
    for name, cases, check in (
        ("round3", MATCHED, matched_cues),
        ("round3-new", NEW, review),
    ):
        rows = read(OUT / (name + ".jsonl"))
        validate(rows, cases)
        if not all(x["live"] for x in rows):
            raise ValueError("Expected live replies")
        cues = [
            (x["case"], x["turn"], sorted(tags)) for x in rows if (tags := check(x))
        ]
        result[name] = {
            "counts": Counter(tag for _, _, tags in cues for tag in tags),
            "review": cues,
        }
    return result


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
