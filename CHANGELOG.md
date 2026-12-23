# Changelog

All notable changes to Wuduh. Versions follow semantic versioning; verdict
semantics changes are called out explicitly because they can flip a
document's PASS / REVIEW / FAIL result.

## 0.2.0 — 2026-12-24

### Changed (verdict semantics)

- The document verdict is now **word-weighted** as well as sentence-counted.
  In 0.1.0 every verdict metric was unweighted by sentence length, so
  appending short easy filler sentences could flip a hard document to PASS:
  one 21-word hard sentence (level 16.17) alone was FAIL, but with five
  copies of the 2-word filler "اشرب الماء." (level 6.2) it became PASS
  (sentence mean 7.86, 16.7% of sentences above target 9) although 67.7% of
  the words were still in the hard sentence. The hard example plus 15 varied
  2-word fillers dropped from FAIL to REVIEW while 76.0% of its words stayed
  above target (word-weighted mean 12.53).
- New audit fields `word_weighted_mean_level` and `pct_words_above_target`
  (also in JSON output, CLI summary, batch output and the HTML report).
  Existing fields are kept for compatibility.
- New policy key `max_pct_words_above_target`. When a policy does not set it
  explicitly it defaults to `max_pct_above_target + 5.0` — a declared slack
  for short-document granularity (the plain example at target 11 has 20.6%
  of words above target against a 20% sentence policy, and stays PASS).
- The mean check now compares the **word-weighted** mean against
  `target + max_mean_level_over_target` (previously the sentence mean).
- FAIL now also triggers when `pct_words_above_target` exceeds twice the
  word policy or the word-weighted mean exceeds `target + 3`; the previous
  sentence-based FAIL condition (% of sentences above target > 2× policy) is
  kept. Reasons state the word-share numbers explicitly.
- `compare_documents` additionally reports word-weighted fields and deltas,
  and its `improved` flag is now judged on the word-weighted mean and
  % of words above target, so a revision cannot "improve" by adding filler.
- Controls are unchanged: plain example @ target 11 stays PASS, plain @ 9
  stays REVIEW, hard @ 9 stays FAIL. Measured before/after table:
  `docs/gate-robustness.json`, rerunnable via
  `python scripts/gate_robustness_benchmark.py` (the "0.1.0 rule" column is
  a simulation of the old sentence-count verdict recomputed from the same
  sentence list, labelled as such).
- Residual bound, stated honestly: word weighting raises the cost of gaming
  rather than making it impossible — filler must exceed roughly 3× the hard
  words before the word-share falls under the default 25% word policy, and
  the hardest/longest sentences are still listed and flagged for human
  review.

### Added

- `scripts/gate_robustness_benchmark.py` and `docs/gate-robustness.json`:
  deterministic filler-gaming benchmark (identical/varied fillers + controls).
- `docs/screenshots/04-gate-robustness.png`: rendering of the real benchmark
  output (agent-drawn sheet, real numbers; regenerate with
  `scripts/screenshot_gate_robustness.py`).
- `CITATION.cff`, this changelog, and regression tests for the filler attack,
  word metrics and the policy override (24 tests total).

## 0.1.0

- Initial release: offline BAREC-trained Arabic readability model
  (held-out test MAE 1.70, QWK 0.711), document audit with PASS / REVIEW /
  FAIL verdict, hard-word table, RTL HTML report, CLI
  (`audit | compare | batch | model-info`) and a GitHub Action.
