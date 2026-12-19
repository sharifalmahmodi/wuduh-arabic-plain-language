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
# Wuduh verdict: FAIL  mean level 13.9/19  target 9  ...
wuduh audit examples/patient-instructions-plain.txt --target 11
# Wuduh verdict: PASS  mean level 9.3/19 ...
wuduh compare old-leaflet.txt new-leaflet.txt   # did the revision actually help?
wuduh batch leaflets/                            # audit a whole folder
wuduh model-info                                 # training data + measured metrics
```

Exit codes are CI-friendly: `0` PASS, `1` REVIEW, `2` FAIL. A GitHub Action is
included (`action.yml`) so a repository of Arabic documents can gate every
pull request on readability.

## What the audit checks

- **Per-sentence level** with a calibrated uncertainty interval; sentences with
  mostly unseen vocabulary are flagged `uncertain_prediction` instead of being
  silently trusted.
- **Document verdict** against a policy (`--policy policy.json`): target level,
  max % of sentences above target, max sentence length.
- **Hard words**: a word-difficulty table learned from the training split
  (17,267 words, smoothed mean level of sentences containing each word).
- **Flags**: long sentences, numbers without a unit or time reference
  (a classic dosage-ambiguity risk), above-target sentences.
- **Actionability**: headings, lists, action cues (اتصل، راجع، خذ…), and
  whether a contact/link is present — readability alone does not make an
  instruction usable.
- **Revision comparison**: mean level and % above target before/after, so a
  rewrite must prove it helped.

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
- Short fragments (headings, labels) are structure, not prose, and are
  excluded from grading.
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
