# Model card — Wuduh readability model

- **Task**: predict a BAREC readability level (1 easiest – 19 hardest) for one
  Arabic sentence; document verdicts aggregate sentence predictions.
- **Architecture**: hashed word unigram/bigram + char 3–5-gram features
  (131,072 buckets) + 8 linguistic features, ridge regression trained with SGD
  from scratch, linear recalibration fit on the dev split.
- **Training data**: BAREC v1.0 train split (54,845 sentences), CAMeL Lab,
  CC BY-SA 4.0. Dev 7,310 / test 7,286 official splits. Raw corpus not
  redistributed here.
- **Measured (test)**: MAE 1.70, within-1 53.8%, within-2 76.5%, QWK 0.711.
  Baselines: length formula MAE 2.16 / QWK 0.458; majority MAE 2.59.
- **Uncertainty**: interval half-width = 80th percentile of dev |residual|
  (±2.75 levels), widened by out-of-vocabulary ratio; empirical test coverage
  80.1%. Sentences with >50% unseen vocabulary are flagged uncertain.
- **Word difficulty table**: 17,267 words with ≥5 training occurrences;
  smoothed mean level of sentences containing the word.
- **Known limits**: MSA/book-domain bias; dialect and technical text are OOD;
  official splits may share source documents (in-distribution metrics);
  a PASS is not a comprehension or correctness guarantee.
- **Reproduce**: `pip install numpy pyarrow && python scripts/train.py`
  (seed 7, ~2.5 min). Runtime inference needs only the Python standard library.
