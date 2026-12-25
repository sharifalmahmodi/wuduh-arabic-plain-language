# Wuduh — Arabic Plain-Language Release Gate

**وضوح** — an offline gate that tells a hospital, NGO, school or government team
whether an Arabic document is actually readable by the people it is written for,
*before* it is published.

Arabic public instructions are often written in dense formal prose. A patient
leaflet, a school notice or an aid-distribution announcement can be perfectly
correct and still fail the reader with low literacy. Wuduh grades every sentence
of a document on the 19-level BAREC readability scale (1 = easiest,
19 = hardest), compares the document against a target level you choose, and
returns a **PASS / REVIEW / FAIL** verdict with the hardest sentences, the hard
words inside them, and a self-contained RTL HTML report — fully offline, with
zero runtime dependencies.

![Wuduh HTML report](docs/screenshots/01-report-overview.png)

## Why this exists

- Readability research for Arabic exists (BAREC, SAMER), but as sentence-level
  demos and shared-task models — not as a document release gate a team can put
  in CI next to its patient leaflets.
- English plain-language checkers do not transfer: Arabic morphology, clitics
  and orthographic variation break English formulas. Wuduh's model is trained
  on 54,845 manually annotated Arabic sentences.
- The documents that matter most (health, aid, legal notices) are exactly the
  ones that should not be uploaded to a cloud API. Wuduh never leaves the
  machine: no network, no telemetry, no API key.

## Measured results (held-out BAREC test split, 7,286 sentences)

| System | MAE ↓ | Within 1 level ↑ | Within 2 levels ↑ | QWK ↑ |
|---|---|---|---|---|
| **Wuduh** | **1.70** | **53.8%** | **76.5%** | **0.711** |
| Length formula (words + avg word length) | 2.16 | 41.7% | 65.5% | 0.458 |
| Majority level (always 12) | 2.59 | 35.2% | 63.4% | 0.000 |

Prediction intervals are calibrated on the dev split (80th percentile of
|residual| = ±2.75 levels) and cover **80.1%** of test sentences, close to
their nominal 80%. Full numbers: [`docs/evaluation.json`](docs/evaluation.json).
Official BAREC splits may share source documents, so treat these as
in-distribution metrics, not cross-domain guarantees.

![Hard vs plain instructions](docs/screenshots/02-hard-vs-plain.png)

## Quick start

```bash
pip install .
wuduh audit examples/patient-instructions-hard.txt --target 9 --html report.html
# Wuduh verdict: FAIL  mean level 14.3/19  word-weighted 14.4/19  target 9  100% of 3 sentences above target, 100% of words above target
wuduh audit examples/patient-instructions-plain.txt --target 11
# Wuduh verdict: PASS  mean level 9.1/19  word-weighted 9.5/19  target 11  17% of 6 sentences above target, 21% of words above target
wuduh compare old-leaflet.txt new-leaflet.txt   # did the revision actually help?
wuduh batch leaflets/                            # audit a whole folder
wuduh model-info                                 # training data + measured metrics
```

Exit codes are CI-friendly: `0` PASS, `1` REVIEW, `2` FAIL, `3` error
(bad policy, empty/unreadable document, batch directory missing or with
nothing to audit — never a silent pass). A GitHub Action is
included (`action.yml`) so a repository of Arabic documents can gate every
pull request on readability.

## What the audit checks

- **Per-sentence level** with a calibrated uncertainty interval; sentences with
  mostly unseen vocabulary are flagged `uncertain_prediction` instead of being
  silently trusted.
- **Document verdict** against a policy (`--policy policy.json`): target level,
  max % of sentences above target, max % of *words* above target
  (`max_pct_words_above_target`; defaults to the sentence policy + 5 points
  when unset, a declared slack for short documents), max sentence length.
  The mean check uses the word-weighted mean level, so the verdict tracks
  the reading burden, not the sentence count — see gate robustness below.
- **Hard words**: a word-difficulty table learned from the training split
  (17,267 words, smoothed mean level of sentences containing each word).
- **Flags**: long sentences, numbers without a unit or time reference
  (a classic dosage-ambiguity risk), above-target sentences.
- **Actionability**: headings, lists, action cues (اتصل، راجع، خذ…), and
  whether a contact/link is present — readability alone does not make an
  instruction usable.
- **Revision comparison**: sentence and word-weighted mean level and % of
  sentences/words above target before/after, so a rewrite must prove it
  helped — adding filler does not count as improvement.

## Gate robustness: filler cannot dilute a hard document (0.2.0)

A release gate that counts sentences can be gamed by appending short easy
filler. Measured on the 0.1.0 rule: one 21-word hard sentence (level 16.17)
alone is **FAIL**, but adding five copies of the 2-word filler «اشرب الماء.»
(level 6.2) flipped it to **PASS** — sentence mean 7.86, 16.7% of sentences
above target 9 — although 67.7% of the words were still in the hard
sentence. The hard example (95 words) plus 15 varied 2-word fillers dropped
to **REVIEW** while 76.0% of its words stayed above target.

Since 0.2.0 the verdict is also word-weighted (word-weighted mean level and
% of words above target, default word policy = sentence policy + 5 points).
Same inputs now measure:

| Variant | Sentence mean | Word-weighted mean | Sentences above | Words above | 0.1.0 rule | 0.2.0 |
|---|---|---|---|---|---|---|
| 1 hard sentence (21 words) | 16.17 | 16.17 | 100.0% | 100.0% | FAIL | **FAIL** |
| + 5 filler sentences | 7.86 | 12.95 | 16.7% | 67.7% | PASS | **FAIL** |
| + 10 filler sentences | 7.11 | 11.31 | 9.1% | 51.2% | PASS | **FAIL** |
| Hard example (95 words) | 14.25 | 14.40 | 100.0% | 100.0% | FAIL | **FAIL** |
| + 15 varied fillers | 7.89 | 12.53 | 16.7% | 76.0% | REVIEW | **FAIL** |
| + 30 varied fillers | 7.33 | 11.40 | 9.1% | 61.3% | REVIEW | **FAIL** |
| Control: plain @ target 11 | 9.12 | 9.50 | 16.7% | 20.6% | PASS | **PASS** |
| Control: plain @ target 9 | 9.12 | 9.50 | 33.3% | 41.2% | REVIEW | **REVIEW** |
| Control: hard @ target 9 | 14.25 | 14.40 | 100.0% | 100.0% | FAIL | **FAIL** |

![Gate robustness benchmark](docs/screenshots/04-gate-robustness.png)

Rerun it yourself (offline, deterministic): `python
scripts/gate_robustness_benchmark.py` writes `docs/gate-robustness.json`.
The "0.1.0 rule" column is a simulation of the old sentence-count verdict
recomputed from the same sentence list, labelled as such in the JSON.
Honest residual bound: word weighting raises the cost of gaming rather than
making it impossible — filler must exceed roughly 3× the hard words before
the word-share falls under the default 25% word policy, and the
hardest/longest sentences are still listed and flagged for human review.

## Gate contract: headings, policy, batch errors (0.3.0)

A gate must not silently not gate. Three measured 0.2.0 gaps are closed in
0.3.0 (rerun: `python scripts/gate_contract_benchmark.py`, writes
`docs/gate-contract.json`; the "0.2.0" columns are labelled simulations of
the old rules recomputed from the same inputs, checked against live 0.2.0
probes before the fix):

- **Headings.** Every `#` line used to be skipped regardless of length, so
  the hard example with each line prefixed `# ` plus one plain 4-word
  sentence **passed** with only 4 of 105 words graded (3.8% coverage). A
  heading longer than 8 words is now prose and is graded (short headings
  stay structure): the same transform is **FAIL** at 99/105 words graded
  (94.3%), and the hard example as all-headings is FAIL at 95/101 (94.1%).
  The audit reports `ungraded_heading_words`, and a document whose ungraded
  short-heading words outnumber its graded words cannot PASS clean.
  Residual bound: prose chopped into many <= 8-word headings is still
  ungraded in aggregate — flagged and counted, not eliminated.
- **Policy validation.** Of 29 invalid policies measured on the plain
  example, 0.2.0 silently accepted 26 and crashed on 3: a typo'd key was
  ignored, `target_level: NaN` and target 99 passed the document, bool and
  string values were coerced. All 29 are now refused by name
  (`PolicyContractError`): unknown keys; `target_level` a finite number in
  [1, 19]; the `max_pct_*` keys finite in [0, 100]; `max_sentence_words` a
  positive int; `max_mean_level_over_target` finite and >= 0. Validation
  cannot stop an operator deliberately choosing a lenient-but-valid
  policy — it stops typos from weakening the gate unnoticed.
- **Batch/input errors exit 3.** `wuduh batch` on an empty directory, a
  missing directory, or one with no `.txt`/`.md` files used to exit 0
  silently. Each now exits 3 with a stderr message; a batch file that
  fails audit is reported per-file, the rest are still audited, and error
  exit 3 dominates any verdict exit. Non-object/invalid-JSON policy files,
  policy contract errors (including `--target nan`) and empty documents
  likewise exit 3 with a message instead of a traceback.

| Case | 0.2.0 rule | 0.3.0 |
|---|---|---|
| Hard example as headings + 1 plain sentence | PASS, 4/105 words graded (3.8%) | **FAIL**, 99/105 graded (94.3%) |
| Hard example, all lines headings | error (no sentences), 0/101 graded | **FAIL**, 95/101 graded (94.1%) |
| Plain example, all lines headings | error (no sentences), 0/38 graded | error (exit 3), 0/38 graded |
| 29 invalid policies (plain doc) | 26 silently accepted, 3 crashed | **29 refused by name** |
| `batch` empty / missing / no `.txt`-`.md` | exit 0, silent | **exit 3**, stderr message |
| Controls: plain @ 11 / plain @ 9 / hard @ 9 | PASS / REVIEW / FAIL | PASS / REVIEW / FAIL (unchanged) |

![Gate contract benchmark](docs/screenshots/05-gate-contract.png)

The screenshot is a rendering of the real benchmark output (agent-drawn
sheet, real numbers from `docs/gate-contract.json`; regenerate with
`scripts/screenshot_gate_contract.py`).

## How the model works

Hashed word unigrams/bigrams + character 3–5-grams (131,072 buckets) and
eight linguistic features (length, long-word ratio, digit/Latin ratios…),
trained as ridge regression from scratch with SGD, then linearly recalibrated
on the dev split. Arabic normalization folds hamza/taa-marbuta/alef-maqsura
variants, strips diacritics and tatweel, and folds Arabic-Indic digits, so
spelling variants share features. The same feature code runs in training and
inference — no train/serve skew. Weights ship as a 604 KB compressed JSON;
inference is pure Python standard library.

Retrain it yourself (downloads BAREC, CC BY-SA 4.0, ~2.5 minutes):

```bash
pip install numpy pyarrow   # training only
python scripts/train.py
```

## Data and attribution

Training data: **BAREC** — Balanced Arabic Readability Evaluation Corpus
(Elmadani, Habash & Taha-Thomure, ACL 2025), 69,441 manually annotated
sentences across 19 readability levels, CC BY-SA 4.0, via
[CAMeL-Lab/BAREC-Corpus-v1.0](https://huggingface.co/datasets/CAMeL-Lab/BAREC-Corpus-v1.0).
The raw corpus is **not** redistributed in this repository; only model weights
derived from it are shipped, with this attribution. See
[`docs/model-card.md`](docs/model-card.md) and
[`docs/prior-art.md`](docs/prior-art.md).

## Limits — read before trusting a PASS

- A level is a statistical estimate, not a comprehension guarantee. Always
  human-review the hardest sentences, especially medical/legal instructions.
- BAREC is mostly Modern Standard Arabic from books and educational texts;
  dialect-heavy or highly technical documents are out of distribution and will
  carry wider intervals and uncertainty flags.
- Wuduh grades readability and basic actionability. It does not check factual
  or medical correctness, and it does not rewrite text for you.
- Short headings (<= 8 words) and labels are structure, not prose, and are
  excluded from grading; longer headings are graded as prose (0.3.0).
  Prose chopped into many short headings remains ungraded in aggregate —
  the audit counts `ungraded_heading_words` and blocks a clean PASS when
  they outnumber the graded words, but a human should still read the
  headings.
- The gate resists filler dilution (see above) but is not game-proof:
  enough easy filler (roughly 3× the hard words) can still pull the
  word-share under policy. The hardest-sentence list and long-sentence
  flags are the human backstop; a PASS is not a comprehension guarantee.
- Short conditional/imperative instructions (إذا…، اتصل…) can be overgraded:
  in BAREC books, conditional sentences are usually long subordinate clauses.
  The uncertainty interval and hardest-sentence list exist for this reason.

## Roadmap

- Dialect-aware calibration sets (Levantine, Egyptian, Gulf, Yemeni).
- Simplification suggestions mined from parallel corpora, human-approved.
- PDF/DOCX input with layout-aware sentence extraction.
- Per-domain policies (health, legal, education) with stricter defaults.

## License

MIT for the code. Model weights are derived from BAREC (CC BY-SA 4.0) — see
attribution above. Developed with AI assistance; all reported metrics are
measured by `scripts/train.py` on the held-out BAREC test split.
