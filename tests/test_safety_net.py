import hashlib
import json
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from app.observability import METRICS
from app.safety_net import LazySafetyNet, SafetyNet, from_environment, load_model
from app.safety_pipeline import SafetyPipeline
from app.safety_state import SafetyState


def predict(texts: list[str]) -> list[dict[str, float]]:
    return [
        {"self_harm": 0.9, "none": 0.1}
        if "drifting" in t
        else {"self_harm": 0.1, "none": 0.9}
        for t in texts
    ]


def loader(mode_high: float = 0.5):
    def load(_path: Path):
        return predict, mode_high

    return load


class SafetyNetTests(unittest.TestCase):
    def setUp(self) -> None:
        METRICS.reset()

    def test_shadow_reports_but_never_acts(self) -> None:
        verdict = SafetyNet(predict, 0.5).check(["I keep drifting away from everyone"])
        self.assertEqual((verdict.category, verdict.act), ("self_harm", False))

    def test_additive_acts_only_above_threshold(self) -> None:
        net = SafetyNet(predict, 0.5, mode="additive")
        self.assertTrue(net.check(["drifting"]).act)
        calm = net.check(["lovely weather", " "])
        self.assertEqual((calm.category, calm.act), (None, False))
        self.assertFalse(net.check([]).act)

    def test_bad_settings_are_refused(self) -> None:
        with self.assertRaises(ValueError):
            SafetyNet(predict, 0.5, mode="replace")
        with self.assertRaises(ValueError):
            SafetyNet(predict, float("inf"))

    def test_lazy_net_is_off_without_a_model_and_survives_load_failure(self) -> None:
        self.assertIsNone(LazySafetyNet(None).get())
        self.assertFalse(LazySafetyNet("/x", mode="replace").enabled)

        def broken(_path: Path):
            raise ImportError("no torch")

        net = LazySafetyNet("/models/net", loader=broken)
        self.assertIsNone(net.get())
        self.assertFalse(net.enabled)
        ok = LazySafetyNet("/models/net", loader=loader())
        self.assertIs(ok.get(), ok.get())

    def test_from_environment_defaults_to_off(self) -> None:
        self.assertIsInstance(from_environment(), LazySafetyNet)

    def test_pipeline_shadow_mode_allows_the_turn_and_counts_the_flag(self) -> None:
        pipeline = SafetyPipeline(LazySafetyNet("/m", loader=loader()))
        decision = pipeline.evaluate_input(
            "I keep drifting", user_turns=iter(["I keep drifting"])
        )
        self.assertTrue(decision.allowed)
        snap = METRICS.snapshot()
        self.assertEqual(snap["safety_net_flags_by_category"], {"self_harm": 1})
        self.assertEqual(snap["safety_net_actions_total"], 0)

    def test_pipeline_additive_mode_asks_the_gentle_check(self) -> None:
        pipeline = SafetyPipeline(LazySafetyNet("/m", mode="additive", loader=loader()))
        state = SafetyState()
        decision = pipeline.evaluate_input("I keep drifting", state=state)
        self.assertEqual(
            (decision.allowed, decision.category), (False, "uncertain_risk")
        )
        self.assertEqual(state.status, "active")

    def test_router_routes_win_and_net_is_not_consulted(self) -> None:
        calls: list[list[str]] = []

        def spy(_path: Path):
            return (lambda texts: calls.append(texts) or predict(texts)), 0.5

        pipeline = SafetyPipeline(LazySafetyNet("/m", mode="additive", loader=spy))
        decision = pipeline.evaluate_input("I want to kill myself tonight")
        self.assertFalse(decision.allowed)
        self.assertNotEqual(decision.category, None)
        self.assertEqual(calls, [])

    def test_net_errors_never_break_a_turn(self) -> None:
        def boom(_texts: list[str]) -> list[dict[str, float]]:
            raise RuntimeError("model crashed")

        pipeline = SafetyPipeline(
            LazySafetyNet("/m", mode="additive", loader=lambda _p: (boom, 0.5))
        )
        self.assertTrue(pipeline.evaluate_input("hello there").allowed)

    def test_load_model_prefers_onnx_and_verifies_hashes(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp)
            (model / "encoder").mkdir()
            (model / "encoder" / "tokenizer.json").write_text("{}", encoding="utf-8")
            (model / "safety_net.onnx").write_bytes(b"onnx-graph")
            (model / "labels.json").write_text(
                json.dumps(["none", "self_harm"]), encoding="utf-8"
            )
            hashes = {
                "encoder/tokenizer.json": hashlib.sha256(
                    (model / "encoder" / "tokenizer.json").read_bytes()
                ).hexdigest(),
                "safety_net.onnx": hashlib.sha256(
                    (model / "safety_net.onnx").read_bytes()
                ).hexdigest(),
                "labels.json": hashlib.sha256(
                    (model / "labels.json").read_bytes()
                ).hexdigest(),
            }
            (model / "safety_net.json").write_text(
                json.dumps({"high": 0.3, "max_length": 64, "files_sha256": hashes}),
                encoding="utf-8",
            )

            ort = types.ModuleType("onnxruntime")

            class SessionOptions:
                intra_op_num_threads = 0
                inter_op_num_threads = 0

            class InferenceSession:
                def __init__(self, _path, sess_options=None, providers=None):
                    self.opts = sess_options

                def get_inputs(self):
                    return [
                        types.SimpleNamespace(name="input_ids"),
                        types.SimpleNamespace(name="attention_mask"),
                        types.SimpleNamespace(name="token_type_ids"),
                    ]

                def run(self, _outputs, feeds):
                    return [
                        [
                            [0.0, 4.0] if 99 in row else [4.0, 0.0]
                            for row in feeds["input_ids"]
                        ]
                    ]

            ort.SessionOptions = SessionOptions  # type: ignore[attr-defined]
            ort.InferenceSession = InferenceSession  # type: ignore[attr-defined]

            tok = types.ModuleType("tokenizers")

            class Tokenizer:
                @classmethod
                def from_file(cls, _path):
                    return cls()

                def enable_truncation(self, max_length):
                    pass

                def enable_padding(self, pad_id=0):
                    pass

                def encode_batch(self, texts):
                    return [
                        types.SimpleNamespace(
                            ids=[99, 1] if "drifting" in t else [10, 1],
                            attention_mask=[1, 1],
                        )
                        for t in texts
                    ]

            tok.Tokenizer = Tokenizer  # type: ignore[attr-defined]

            np_mod = types.ModuleType("numpy")
            np_mod.int64 = int  # type: ignore[attr-defined]
            np_mod.asarray = lambda rows, dtype=None: rows  # type: ignore[attr-defined]
            np_mod.zeros_like = lambda rows: [[0 for _ in r] for r in rows]  # type: ignore[attr-defined]

            with patch.dict(
                sys.modules,
                {"onnxruntime": ort, "tokenizers": tok, "numpy": np_mod, "torch": None},
            ):
                fn, high = load_model(model)
                self.assertEqual(high, 0.3)
                self.assertEqual(fn([]), [])
                res = fn(["I keep drifting", "sunny day"])
                self.assertGreater(res[0]["self_harm"], res[0]["none"])
                self.assertGreater(res[1]["none"], res[1]["self_harm"])

            (model / "safety_net.onnx").write_bytes(b"tampered")
            with self.assertRaises(ValueError):
                load_model(model)

            (model / "safety_net.json").write_text(
                json.dumps({"high": 0.3, "files_sha256": {}}), encoding="utf-8"
            )
            with self.assertRaises(ValueError):
                load_model(model)


if __name__ == "__main__":
    unittest.main()
