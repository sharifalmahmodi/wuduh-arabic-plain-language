"""Ordinal Arabic readability model: hashed n-gram ridge regression.

Trained on BAREC (CAMeL Lab, CC BY-SA 4.0) by scripts/train.py; weights ship
as compressed JSON so inference is offline and dependency-free.
Levels run 1 (easiest) to 19 (hardest) on the BAREC scale.
"""
from __future__ import annotations

import gzip
import json
import os
from dataclasses import dataclass

from .features import dense_features, scale, sparse_features
from .normalize import arabic_tokens

_DATA = os.path.join(os.path.dirname(__file__), "data")

BANDS = [
    (3, "early / مبكر"), (6, "primary / ابتدائي"), (9, "middle / متوسط"),
    (12, "secondary / ثانوي"), (15, "undergraduate / جامعي"),
    (19, "postgraduate / دراسات عليا"),
]


def band(level: float) -> str:
    for cap, name in BANDS:
        if level <= cap:
            return name
    return BANDS[-1][1]


@dataclass
class Prediction:
    level: float
    low: float
    high: float
    uncertain: bool
    oov_ratio: float


class ReadabilityModel:
    def __init__(self, payload: dict):
        self.bias = float(payload["bias"])
        self.weights = {int(k): float(v) for k, v in payload["weights"].items()}
        self.dense_weights = [float(v) for v in payload["dense_weights"]]
        self.interval = float(payload.get("interval_half_width", 2.0))
        cal = payload.get("calibration", {})
        self.cal_a = float(cal.get("a", 1.0)); self.cal_b = float(cal.get("b", 0.0))
        self.meta = payload.get("meta", {})
        self.word_difficulty: dict[str, float] = {}
        self.vocab: set[str] = set()

    @classmethod
    def load(cls, path: str | None = None) -> "ReadabilityModel":
        path = path or os.path.join(_DATA, "model.json.gz")
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            model = cls(json.load(fh))
        wd_path = os.path.join(_DATA, "word_difficulty.json.gz")
        if os.path.exists(wd_path):
            with gzip.open(wd_path, "rt", encoding="utf-8") as fh:
                model.word_difficulty = {k: float(v) for k, v in json.load(fh).items()}
            model.vocab = set(model.word_difficulty)
        return model

    def predict(self, text: str) -> Prediction:
        sparse = sparse_features(text)
        score = self.bias + scale(sparse) * sum(
            self.weights.get(k, 0.0) * v for k, v in sparse.items()
        )
        score += sum(w * v for w, v in zip(self.dense_weights, dense_features(text)))
        level = min(19.0, max(1.0, self.cal_a * score + self.cal_b))
        toks = arabic_tokens(text)
        oov = (sum(1 for t in toks if t not in self.vocab) / len(toks)) if toks and self.vocab else 0.0
        # Widen the interval when much of the vocabulary was never seen in training.
        half = self.interval * (1.0 + oov)
        return Prediction(
            level=round(level, 2),
            low=round(max(1.0, level - half), 2),
            high=round(min(19.0, level + half), 2),
            uncertain=bool(oov > 0.5 or len(toks) < 3),
            oov_ratio=round(oov, 3),
        )

    def hard_words(self, text: str, target_level: float, limit: int = 8) -> list[dict]:
        seen: dict[str, float] = {}
        for tok in arabic_tokens(text):
            diff = self.word_difficulty.get(tok)
            if diff is not None and diff > target_level + 2:
                seen[tok] = diff
        ranked = sorted(seen.items(), key=lambda kv: -kv[1])[:limit]
        return [{"word": w, "difficulty": round(d, 1)} for w, d in ranked]
