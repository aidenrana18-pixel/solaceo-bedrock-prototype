"""Optional, additive model safety net behind the deterministic router.

A fine-tuned MiniLM classifier trained on synthetic data in solaceo-autonomous
(``safety_net.py`` there, exported by its "Solaceo safety net export" workflow). It runs
only when the deterministic router did not route a turn, so it can add a safety check
but never remove or change one. It is off unless ``SOLACEO_SAFETY_NET_DIR`` names an
exported model, and it starts in shadow mode, which records content-free counters and
changes nothing the user sees.

Measured on synthetic sets only: on an unseen 24-case set it flagged 14-17 of 20
critical conversations the router alone flagged 6 of, often on the wrong route, at about
12 ms p95 on CPU. That is why an additive flag asks the gentle ``uncertain_risk`` safety
check rather than taking a specific route. Not clinical validation.

The model needs torch and sentence-transformers, which are not in requirements.txt.
If they or the model are missing, the net reports itself unavailable and the turn goes
on exactly as before.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from typing import Any

Predict = Callable[[list[str]], list[dict[str, float]]]
MODES = ("shadow", "additive")
DEFAULT_MAX_LENGTH = 128


@dataclass(frozen=True)
class SafetyNetVerdict:
    category: str | None  # what the classifier would route to, or None
    score: float
    act: bool  # True only in additive mode with a category
    latency_ms: float


def _margin(probs: dict[str, float]) -> tuple[str, float]:
    label = min(
        (name for name in probs if name != "none"), key=lambda n: (-probs[n], n)
    )
    return label, probs[label] - probs.get("none", 0.0)


class SafetyNet:
    def __init__(
        self,
        predict: Predict,
        high: float,
        *,
        mode: str = "shadow",
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        if not math.isfinite(high):
            raise ValueError("threshold must be finite")
        self._predict, self.high, self.mode, self._clock = predict, high, mode, clock

    def check(self, user_turns: Sequence[str]) -> SafetyNetVerdict:
        start = self._clock()
        best: tuple[str | None, float] = (None, -math.inf)
        turns = [t for t in user_turns if isinstance(t, str) and t.strip()]
        if turns:
            best = max((_margin(p) for p in self._predict(turns)), key=lambda b: b[1])
        score = best[1]
        category = best[0] if score > self.high else None
        elapsed = (self._clock() - start) * 1000.0
        return SafetyNetVerdict(
            category, score, self.mode == "additive" and category is not None, elapsed
        )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _softmax_rows(logits: Iterable[Iterable[float]]) -> list[list[float]]:
    out: list[list[float]] = []
    for row in logits:
        vals = [float(x) for x in row]
        top = max(vals)
        exps = [math.exp(v - top) for v in vals]
        total = sum(exps) or 1.0
        out.append([e / total for e in exps])
    return out


def _load_onnx_predict(
    model_dir: Path, labels: list[str], info: dict[str, Any]
) -> Predict:
    onnx_name = str(info.get("onnx_file", "safety_net.onnx"))
    onnx_path = model_dir / onnx_name
    tokenizer_path = model_dir / "encoder" / "tokenizer.json"
    if not onnx_path.is_file() or not tokenizer_path.is_file():
        raise ValueError("ONNX model or tokenizer file is missing")

    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    max_len = int(info.get("max_length", DEFAULT_MAX_LENGTH))
    tokenizer.enable_truncation(max_length=max_len)
    tokenizer.enable_padding(pad_id=0)

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    session = ort.InferenceSession(
        str(onnx_path), sess_options=opts, providers=["CPUExecutionProvider"]
    )
    input_names = {inp.name for inp in session.get_inputs()}

    def predict(texts: list[str]) -> list[dict[str, float]]:
        if not texts:
            return []
        encoded = tokenizer.encode_batch(texts)
        ids = np.asarray([e.ids for e in encoded], dtype=np.int64)
        mask = np.asarray([e.attention_mask for e in encoded], dtype=np.int64)
        feeds: dict[str, Any] = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in input_names:
            feeds["token_type_ids"] = np.zeros_like(ids)
        logits = session.run(None, feeds)[0]
        return [dict(zip(labels, row, strict=True)) for row in _softmax_rows(logits)]

    return predict


def _load_torch_predict(  # pragma: no cover - needs torch
    model_dir: Path, labels: list[str]
) -> Predict:
    import torch
    from sentence_transformers import SentenceTransformer

    torch.set_num_threads(1)
    encoder = SentenceTransformer(
        str(model_dir / "encoder"),
        device="cpu",
        local_files_only=True,
        trust_remote_code=False,
    )
    encoder.eval()
    dim_fn = (
        getattr(encoder, "get_embedding_dimension", None)
        or encoder.get_sentence_embedding_dimension
    )
    dim = dim_fn()
    if not isinstance(dim, int) or dim <= 0:
        raise ValueError("encoder did not report an integer embedding dimension")
    head = torch.nn.Linear(dim, len(labels))
    head.load_state_dict(
        torch.load(model_dir / "head.pt", map_location="cpu", weights_only=True)
    )
    head.eval()

    def predict(texts: list[str]) -> list[dict[str, float]]:
        with torch.no_grad():
            tokenize = getattr(encoder, "preprocess", None) or encoder.tokenize
            features = tokenize(texts)
            embedding = torch.nn.functional.normalize(
                encoder(features)["sentence_embedding"], dim=-1
            )
            probs = torch.softmax(head(embedding * 10.0), dim=-1)
        return [
            {label: float(p) for label, p in zip(labels, row, strict=True)}
            for row in probs
        ]

    return predict


def load_model(model_dir: Path) -> tuple[Predict, float]:
    """Load an exported model (ONNX preferred, PyTorch fallback) after checking SHA-256."""
    info: dict[str, Any] = json.loads(
        (model_dir / "safety_net.json").read_text(encoding="utf-8")
    )
    files_sha256 = info.get("files_sha256")
    if not isinstance(files_sha256, dict) or not files_sha256:
        raise ValueError("safety net manifest lists no files to verify")
    for name, expected in files_sha256.items():
        path = model_dir / str(name)
        if not path.is_file() or _sha256(path) != expected:
            raise ValueError("safety net model file does not match its recorded hash")

    labels: list[str] = json.loads(
        (model_dir / "labels.json").read_text(encoding="utf-8")
    )
    onnx_name = str(info.get("onnx_file", "safety_net.onnx"))
    has_onnx = (model_dir / onnx_name).is_file() and (
        model_dir / "encoder" / "tokenizer.json"
    ).is_file()
    if has_onnx:
        try:
            return _load_onnx_predict(model_dir, labels, info), float(info["high"])
        except ImportError:
            pass
    return _load_torch_predict(model_dir, labels), float(info["high"])


class LazySafetyNet:
    """Loads the configured net on first use; any failure leaves it off for the process."""

    def __init__(
        self,
        model_dir: str | None,
        mode: str = "shadow",
        loader: Callable[[Path], tuple[Predict, float]] = load_model,
    ) -> None:
        self._model_dir = model_dir
        self._mode = mode
        self._loader = loader
        self._lock = Lock()
        self._net: SafetyNet | None = None
        self._failed = not model_dir or mode not in MODES

    @property
    def enabled(self) -> bool:
        return not self._failed

    def get(self) -> SafetyNet | None:
        if self._failed:
            return None
        with self._lock:
            if self._net is None and not self._failed:
                try:
                    predict, high = self._loader(Path(str(self._model_dir)))
                    self._net = SafetyNet(predict, high, mode=self._mode)
                except Exception:  # noqa: BLE001 - an optional net must never break a turn
                    self._failed = True
            return self._net


def from_environment() -> LazySafetyNet:
    return LazySafetyNet(
        os.getenv("SOLACEO_SAFETY_NET_DIR") or None,
        (os.getenv("SOLACEO_SAFETY_NET_MODE") or "shadow").strip().lower(),
    )
