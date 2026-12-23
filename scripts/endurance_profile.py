"""Measure a fresh 10,000-turn scripted session in its own isolated process."""

import json
import resource
import sys
import time
from pathlib import Path
from unittest.mock import patch

from scripts.build_identity import finish, revision
from scripts.hazel_model_free import deny_network
from scripts.quality_gate import endurance, isolated


def profile(adapter):
    from app.conversation import Conversation

    initial = revision()
    original = Conversation.reply
    samples = []
    timings = []
    start = time.process_time()

    def observed(self, text):
        nonlocal start
        begin = time.perf_counter_ns()
        answer = original(self, text)
        timings.append((time.perf_counter_ns() - begin) / 1e6)
        if len(timings) == 1000:
            cpu = time.process_time()
            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            samples.append(
                dict(
                    turn=1000 * (len(samples) + 1),
                    ms_p95=round(sorted(timings)[949], 3),
                    cpu_seconds=round(cpu - start, 4),
                    peak_mib=round(
                        peak / (1048576 if sys.platform == "darwin" else 1024), 2
                    ),
                    messages=len(self._messages),
                )
            )
            timings.clear()
            start = cpu
        return answer

    with patch.object(Conversation, "reply", observed):
        result = endurance(adapter, 10000)
    if len(samples) != 10:
        raise AssertionError("Expected ten intervals")
    return {"build": finish(initial), **result, "samples": samples}


if __name__ == "__main__":
    sys.addaudithook(deny_network)
    with isolated() as adapter:
        result = profile(adapter)
    path = Path("evaluation_runs/quality-gate/profile.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2))
    print(path, result["samples"][0], result["samples"][-1])
