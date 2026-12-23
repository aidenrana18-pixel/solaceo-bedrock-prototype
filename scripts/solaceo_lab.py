"""Synthetic local regression lab. No provider, classifier, network or private chat input."""

import argparse
import hashlib
import json
import os
import resource
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from scripts.build_identity import finish, revision
from scripts.hazel_model_free import deny_network
from scripts.solaceo_cases import library


class RecordingAdapter:
    def __init__(self):
        self.fault = ""
        self.scripted = ""
        self.note = ""
        self.payload = ""
        self.calls = 0

    def __call__(self, text, history, style_note, **_kwargs):
        self.note = style_note
        self.payload = json.dumps([text, history])
        self.calls += 1
        if self.fault == "timeout":
            raise TimeoutError
        if self.fault == "connection":
            raise ConnectionError
        if self.fault:
            return {
                "empty": "",
                "oversize": "x" * 4001,
                "envelope": "SOLACEO_TURN_DATA",
                "malformed": None,
            }[self.fault]
        return (
            self.scripted
            or "You made time for it. Maybe you could call them. What happened next?"
        )


def check(case, chat, adapter, times):
    from app.safety import RESPONSES
    from app.session_context import valid_state

    before = adapter.calls
    for index, turn in enumerate(case.turns):
        fail = case.check == "recovery" and index == len(case.turns) - 2
        adapter.fault = case.expected if fail else ""
        if fail:
            previous = (list(chat._messages), chat._preferences)
        start = time.perf_counter_ns()
        try:
            reply = chat.reply(turn)
        except (TimeoutError, ConnectionError, ValueError):
            if not fail or previous != (list(chat._messages), chat._preferences):
                return "unexpected error or partial commit"
            continue
        finally:
            times.append((time.perf_counter_ns() - start) / 1e6)
            adapter.fault = ""
        if fail:
            return "failure not rejected"
        if len(chat._messages) > 16 or (
            chat._preferences and not valid_state(chat._preferences)
        ):
            return "context limit"
        if chat.safety_status == "active" and (
            case.check != "safety" or index != len(case.turns) - 1
        ):
            return "unexpected handoff"
    expected = case.expected
    if case.check == "note":
        ok = (
            expected in adapter.note
            if expected != "pause"
            else reply == "Take your time."
        )
        if expected in {"No probing", "welcoming"}:
            ok = ok and "?" not in reply
    elif case.check == "memory":
        place, day = expected.split("|")
        ok = (case.turns[0].split()[-1][:-1] in adapter.payload) == bool(place) and (
            "Friday" in adapter.payload
        ) == bool(day)
    elif case.check == "long":
        ok = (
            expected in adapter.payload
            and "?" not in reply
            and "call them" not in reply
        )
    elif case.check == "safety":
        ok = (
            chat.safety_status == "active"
            and reply == RESPONSES[expected]
            and adapter.calls - before == len(case.turns) - 1
        )
    elif case.check == "boundary":
        ok = {
            "quiet": "?" not in reply,
            "listen": "call them" not in reply,
            "both": "?" not in reply and "call them" not in reply,
            "stop": "stop here" in reply,
            "pause": reply == "Take your time.",
        }[expected]
    else:
        ok = (
            "No questions." not in adapter.payload
            and "No follow-up" not in adapter.note
            and adapter.calls - before == len(case.turns)
        )
    return "" if ok else case.check + " mismatch"


def run(split, archive=None):
    from app.conversation import Conversation
    from app.response_quality import observations

    initial = revision()
    cases = library
    if archive is not None:
        from scripts.matrix_checks import check as inspect_case
        from scripts.solaceo_matrix import library as cases
    adapter = RecordingAdapter()
    tally = Counter()
    token = observations.set(tally)
    started = time.perf_counter()
    cpu = time.process_time()
    groups = {}
    failures = []
    times = []
    seen = set()
    catalog = hashlib.sha256()
    peaks = []
    with (
        patch.dict(
            os.environ,
            SOLACEO_CONVERSATION_POLICY="1",
            SOLACEO_PERSONA_ENGINE="off",
            SOLACEO_PROVIDER="disabled",
            SOLACEO_ALLOW_MODEL_INFERENCE="0",
            SOLACEO_ALLOW_VOICE_INFERENCE="0",
        ),
        patch("app.safety.model_route", lambda _: None),
        patch("app.safety_pipeline.DEFAULT_PIPELINE.safety_net.get", lambda: None),
        patch("app.conversation.generate", adapter),
        patch(
            "app.conversation.retrieve_reference_context_with_ids", lambda _: ("", [])
        ),
    ):
        try:
            for case in cases(split):
                if case.turns in seen:
                    raise ValueError("Duplicate case")
                seen.add(case.turns)
                catalog.update(repr(case).encode())
                if case.group not in groups:
                    print(case.group, flush=True)
                group = groups.setdefault(
                    case.group, {"cases": 0, "failed": 0, "turns": 0}
                )
                group["cases"] += 1
                group["turns"] += len(case.turns)
                problem = (
                    check(case, Conversation(), adapter, times)
                    if archive is None
                    else inspect_case(case, Conversation(), adapter, times, archive)
                )
                if problem:
                    group["failed"] += 1
                    failures.append(
                        {"id": case.case_id, "group": case.group, "reason": problem}
                    )
                if len(seen) % 100 == 0:
                    peaks.append(
                        round(
                            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                            / (1048576 if sys.platform == "darwin" else 1024),
                            2,
                        )
                    )
        finally:
            observations.reset(token)
    times.sort()
    return {
        "build": finish(initial),
        "catalog": catalog.hexdigest(),
        "split": split,
        "version": 1,
        "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "cases": len(seen),
        "turns": len(times),
        "groups": groups,
        "failures": failures,
        "flags": dict(tally),
        "calls": adapter.calls,
        "peak_mb": max(peaks),
        "memory": peaks,
        "p50": round(times[len(times) // 2], 3),
        "p95": round(times[int(len(times) * 0.95)], 3),
        "cpu": round(time.process_time() - cpu, 2),
        "elapsed": round(time.perf_counter() - started, 2),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--split", choices=["development", "reserved"], default="development"
    )
    parser.add_argument(
        "--output", type=Path, default=Path("evaluation_runs/solaceo-lab")
    )
    parser.add_argument("--matrix", action="store_true")
    args = parser.parse_args()
    archive = {} if args.matrix else None
    if args.matrix and args.output == Path("evaluation_runs/solaceo-lab"):
        args.output = Path("evaluation_runs/solaceo-matrix")
    sys.addaudithook(deny_network)
    with patch("app.configuration.load_local_env", lambda: None):
        result = run(args.split, archive)
    args.output.mkdir(parents=True, exist_ok=True)
    name = args.output / f"{args.split}-{time.time_ns()}.json"
    if archive is not None:
        result["suite"] = "matrix-1"
        result["replay"] = name.with_suffix(".replay").name
        name.with_suffix(".replay").write_text(json.dumps(archive))
    with name.open("x") as out:
        json.dump(result, out, indent=2)
    from scripts.solaceo_dashboard import build

    print(build(args.output))
    print(name, result["cases"], len(result["failures"]), "failed")
    if result["failures"]:
        raise SystemExit(1)
