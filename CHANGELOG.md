# Changelog

All notable changes to Wuduh. Versions follow semantic versioning; verdict
semantics changes are called out explicitly because they can flip a
document's PASS / REVIEW / FAIL result.

## 0.3.0 — 2026-12-25

Gate-contract release: three ways the gate could silently not gate are
closed. No model change; headline metrics and the clean controls are
unchanged (plain @ target 11 PASS, plain @ 9 REVIEW, hard @ 9 FAIL, with
byte-identical sentence levels). Measured before/after table:
`docs/gate-contract.json`, rerunnable via
`python scripts/gate_contract_benchmark.py` (the "0.2.0" columns are
labelled simulations of the old rules recomputed from the same inputs,
checked against live 0.2.0 probes before the fix).

### Changed (verdict semantics)

- **Headings longer than 8 words are prose and are graded.** Before, every
  `#` line was skipped regardless of length: the hard example with every
  line prefixed `# ` plus one plain 4-word sentence PASSED with only 4 of
  105 words graded (3.8% coverage). Now that transform is FAIL with 99/105
  words graded (94.3%), and the hard example as all-headings is FAIL at
  95/101 (94.1%; only its 6-word title stays exempt). Short headings
  (<= 8 words) remain structure. New audit field `ungraded_heading_words`;
  when ungraded short-heading words outnumber graded words the document
  cannot PASS clean (a reason is added, so it lands in REVIEW unless a
  FAIL condition already trips). Residual bound, stated honestly: prose
  chopped into many <= 8-word headings is still ungraded in aggregate —
  now flagged and counted, not eliminated.
- **Invalid policies are refused by name** (`PolicyContractError`, a
  `ValueError` subclass, also exported from `wuduh`). Before, of 29
  invalid policies measured on the plain example, 26 were silently
  accepted and 3 crashed inconsistently: a typo'd key (`target_levl`) was
  ignored, `target_level: NaN` and target 99/inf PASSED the document, and
  bool/string values were coerced. Now all 29 are refused with the
  offending key named: unknown keys; `target_level` must be a finite
  number in [1, 19]; `max_pct_above_target` /
  `max_pct_words_above_target` finite in [0, 100]; `max_sentence_words` a
  positive int; `max_mean_level_over_target` finite and >= 0; bool/string
  values and non-dict policies refused, never coerced.
- **Errors exit 3, distinct from PASS 0 / REVIEW 1 / FAIL 2.** Before,
  `wuduh batch` on an empty directory, a missing directory, and a directory
  with no `.txt`/`.md` files all exited 0 with no output — CI green having
  audited nothing. Now each exits 3 with a stderr message. A batch file
  that fails audit (e.g. empty) is reported per-file, the remaining files
  are still audited, and error exit 3 dominates any verdict exit. The same
  exit-3-with-message applies to a non-object or invalid-JSON policy file,
  a policy contract error (including `--target nan`), and auditing an
  empty/no-sentence document (previously a traceback).

### Added

- `scripts/gate_contract_benchmark.py` and `docs/gate-contract.json`:
  deterministic heading-transform / invalid-policy-grid / batch benchmark
  with preregistered bars (heading attack must not PASS at >= 90% graded
  coverage; 100% of invalid policies refused by name; batch empty/missing
  exit non-zero; controls unchanged) — all bars trip.
- `docs/screenshots/05-gate-contract.png`: rendering of the real benchmark
  output (agent-drawn sheet, real numbers; regenerate with
  `scripts/screenshot_gate_contract.py`).
- Regression tests for heading prose/short-heading exemption, every
  invalid-policy family, CLI exit-3 paths and batch errors (37 tests
  total).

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
