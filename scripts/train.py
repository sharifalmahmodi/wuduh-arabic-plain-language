#!/usr/bin/env python3
"""Train Wuduh on BAREC and write the shipped model + evaluation report.

Training-only dependencies: numpy, pyarrow (pip install numpy pyarrow).
Runtime inference is stdlib-only. Data: BAREC (CAMeL Lab), CC BY-SA 4.0,
https://huggingface.co/datasets/CAMeL-Lab/BAREC-Corpus-v1.0
The raw corpus is downloaded to a cache dir and never committed to this repo.
"""
from __future__ import annotations

import collections
import gzip
import json
import math
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from wuduh.features import DIM, dense_features, scale, sparse_features  # noqa: E402
from wuduh.normalize import arabic_tokens  # noqa: E402

import numpy as np  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
CACHE = os.environ.get("BAREC_CACHE", "/tmp/barec")
EPOCHS = 10
SEED = 7


def download() -> dict[str, str]:
    os.makedirs(CACHE, exist_ok=True)
    url = "https://huggingface.co/api/datasets/CAMeL-Lab/BAREC-Corpus-v1.0/parquet"
    req = urllib.request.Request(url, headers={"User-Agent": "wuduh-train/0.1"})
    manifest = json.load(urllib.request.urlopen(req, timeout=60))
    paths = {}
    for split, urls in manifest["default"].items():
        dest = os.path.join(CACHE, f"barec-{split}.parquet")
        if not os.path.exists(dest):
            print(f"downloading {split} ...")
            urllib.request.urlretrieve(urls[0], dest)
        paths[split] = dest
    return paths


def load(path: str):
    table = pq.read_table(path)
    return (table.column("Sentence").to_pylist(),
            np.array(table.column("Readability_Level_19").to_pylist(), dtype=float))


def qwk(y: np.ndarray, p: np.ndarray) -> float:
    y = y.astype(int)
    p = np.clip(np.round(p), 1, 19).astype(int)
    n = 19
    observed = np.zeros((n, n))
    for a, b in zip(y, p):
        observed[a - 1, b - 1] += 1
    weights = np.array([[(i - j) ** 2 / (n - 1) ** 2 for j in range(n)] for i in range(n)])
    expected = np.outer(observed.sum(1), observed.sum(0)) / observed.sum()
    return float(1 - (weights * observed).sum() / (weights * expected).sum())


def metrics(y: np.ndarray, p: np.ndarray) -> dict:
    return {
        "mae": round(float(np.mean(np.abs(p - y))), 3),
        "within_1_level": round(float(np.mean(np.abs(np.round(p) - y) <= 1)), 3),
        "within_2_levels": round(float(np.mean(np.abs(np.round(p) - y) <= 2)), 3),
        "qwk": round(qwk(y, p), 3),
    }


def main() -> None:
    started = time.time()
    paths = download()
    train_x, train_y = load(paths["train"])
    dev_x, dev_y = load(paths["dev"])
    test_x, test_y = load(paths["test"])
    print(f"train={len(train_x)} dev={len(dev_x)} test={len(test_x)}")

    sparse = [sparse_features(x) for x in train_x]
    dense = [dense_features(x) for x in train_x]
    scales = [scale(f) for f in sparse]

    weights = np.zeros(DIM)
    dense_w = np.zeros(len(dense[0]))
    bias = float(train_y.mean())
    rng = np.random.default_rng(SEED)
    for epoch in range(EPOCHS):
        lr = 0.06 / (1 + epoch * 0.7)
        for i in rng.permutation(len(sparse)):
            f, s = sparse[i], scales[i]
            pred = bias + s * sum(weights[k] * v for k, v in f.items()) \
                + float(np.dot(dense_w, dense[i]))
            err = pred - train_y[i]
            for k, v in f.items():
                weights[k] -= lr * (err * v * s + 1e-5 * weights[k])
            dense_w -= lr * (err * np.array(dense[i]) + 1e-4 * dense_w)
            bias -= lr * err * 0.05
        print(f"epoch {epoch + 1}/{EPOCHS}  {time.time() - started:.0f}s")

    def predict(texts):
        out = []
        for text in texts:
            f = sparse_features(text)
            out.append(bias + scale(f) * sum(weights[k] * v for k, v in f.items())
                       + float(np.dot(dense_w, dense_features(text))))
        return np.clip(np.array(out), 1, 19)

    raw_dev = predict(dev_x)
    cal_a, cal_b = np.polyfit(raw_dev, dev_y, 1)
    print(f"calibration a={cal_a:.3f} b={cal_b:.3f}")
    dev_pred = np.clip(cal_a * raw_dev + cal_b, 1, 19)
    test_pred = np.clip(cal_a * predict(test_x) + cal_b, 1, 19)
    # Conformal-style interval: 80th percentile of |residual| on dev.
    interval = float(np.quantile(np.abs(dev_pred - dev_y), 0.80))
    coverage = float(np.mean(np.abs(test_pred - test_y) <= interval))

    majority = np.full_like(test_y, 12.0)
    # Length-only formula baseline, fit on train by least squares.
    def length_feats(texts):
        rows = []
        for t in texts:
            toks = arabic_tokens(t)
            rows.append([1.0, len(toks),
                         (sum(len(w) for w in toks) / len(toks)) if toks else 0.0])
        return np.array(rows)
    coef, *_ = np.linalg.lstsq(length_feats(train_x), train_y, rcond=None)
    length_pred = np.clip(length_feats(test_x) @ coef, 1, 19)

    evaluation = {
        "dataset": "BAREC v1.0 (CAMeL Lab), CC BY-SA 4.0",
        "splits": {"train": len(train_x), "dev": len(dev_x), "test": len(test_x)},
        "model_test": metrics(test_y, test_pred),
        "model_dev": metrics(dev_y, dev_pred),
        "baseline_majority_level_12_test": metrics(test_y, majority),
        "baseline_length_formula_test": metrics(test_y, length_pred),
        "interval_half_width_80pct_dev": round(interval, 2),
        "interval_coverage_on_test": round(coverage, 3),
        "train_seconds": round(time.time() - started, 1),
        "note": "Official BAREC splits; splits may share source documents, "
                "so treat metrics as in-distribution, not cross-domain.",
    }
    print(json.dumps(evaluation, indent=2))

    # Word difficulty: smoothed mean level of training sentences containing the word.
    totals: dict[str, list[float]] = collections.defaultdict(lambda: [0.0, 0])
    global_mean = float(train_y.mean())
    for text, level in zip(train_x, train_y):
        for tok in set(arabic_tokens(text)):
            totals[tok][0] += level
            totals[tok][1] += 1
    difficulty = {
        tok: round((total + 5 * global_mean) / (count + 5), 2)
        for tok, (total, count) in totals.items() if count >= 5
    }

    data_dir = os.path.join(ROOT, "src", "wuduh", "data")
    os.makedirs(data_dir, exist_ok=True)
    payload = {
        "bias": round(bias, 4),
        "weights": {str(i): round(float(w), 4)
                    for i, w in enumerate(weights) if abs(w) > 0.005},
        "dense_weights": [round(float(w), 4) for w in dense_w],
        "interval_half_width": round(interval, 3),
        "calibration": {"a": round(float(cal_a), 4), "b": round(float(cal_b), 4)},
        "meta": evaluation,
    }
    with gzip.open(os.path.join(data_dir, "model.json.gz"), "wt", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False)
    with gzip.open(os.path.join(data_dir, "word_difficulty.json.gz"), "wt",
                   encoding="utf-8") as fh:
        json.dump(difficulty, fh, ensure_ascii=False)
    with open(os.path.join(ROOT, "docs", "evaluation.json"), "w", encoding="utf-8") as fh:
        json.dump(evaluation, fh, ensure_ascii=False, indent=2)
    print(f"model weights kept: {len(payload['weights'])}  "
          f"word difficulty entries: {len(difficulty)}")


if __name__ == "__main__":
    main()
