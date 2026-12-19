"""Hashed n-gram + linguistic features shared by training and inference.

The exact same function runs in scripts/train.py and at inference time, so
there is no train/serve skew. Pure stdlib: inference needs no dependencies.
"""
from __future__ import annotations

import hashlib
import math

from .normalize import normalize, tokens

DIM = 1 << 17
DENSE_NAMES = [
    "log_words", "avg_word_len", "long_word_ratio", "digit_ratio",
    "punct_ratio", "latin_ratio", "question", "exclaim",
]


def _bucket(key: str, dim: int = DIM) -> int:
    return int(hashlib.md5(key.encode("utf-8")).hexdigest()[:8], 16) % dim


def sparse_features(text: str, dim: int = DIM) -> dict[int, float]:
    toks = tokens(text)
    out: dict[int, float] = {}

    def add(key: str, value: float) -> None:
        b = _bucket(key, dim)
        out[b] = out.get(b, 0.0) + value

    for w in toks:
        add("w:" + w, 1.0)
    for a, b in zip(toks, toks[1:]):
        add("b:" + a + " " + b, 0.7)
    joined = " ".join(toks)
    for n, weight in ((3, 0.30), (4, 0.30), (5, 0.20)):
        for i in range(len(joined) - n + 1):
            add(f"c{n}:" + joined[i:i + n], weight)
    return out


def dense_features(text: str) -> list[float]:
    toks = tokens(text)
    n = max(1, len(toks))
    norm = normalize(text)
    chars = max(1, len(norm))
    return [
        math.log1p(len(toks)),
        sum(len(t) for t in toks) / n,
        sum(1 for t in toks if len(t) >= 7) / n,
        sum(c.isdigit() for c in norm) / chars,
        sum(c in "،؛:()«»\"'" for c in norm) / chars,
        sum(c.isascii() and c.isalpha() for c in norm) / chars,
        1.0 if "؟" in text or "?" in text else 0.0,
        1.0 if "!" in text else 0.0,
    ]


def scale(sparse: dict[int, float]) -> float:
    return 1.0 / max(1.0, math.sqrt(sum(v * v for v in sparse.values())))
