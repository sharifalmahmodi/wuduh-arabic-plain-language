#!/usr/bin/env python3
"""Gate-robustness benchmark: can filler sentences game the verdict?

Deterministic and rerunnable (offline, stdlib only):

    python scripts/gate_robustness_benchmark.py

Writes docs/gate-robustness.json and prints a table. For every variant it
reports two verdicts on the *same* audited sentences:

- "before": a simulation of the 0.1.0 rule, recomputed from the sentence
  list using only sentence-count metrics (sentence mean, % of sentences
  above target, long-sentence flags). This is labelled a simulation, not a
  run of the old release.
- "after": the actual current audit, whose verdict also uses word-weighted
  metrics (word-weighted mean, % of words above target).

Attack variants append short easy filler sentences to hard text. Under the
0.1.0 rule a handful of 2-word fillers flips FAIL to PASS/REVIEW although
most words remain in hard sentences; the word-weighted gate must not pass
them. Controls (plain/hard examples) must keep their verdicts.
"""
from __future__ import annotations

import json
import os
import statistics
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from wuduh.audit import DEFAULT_POLICY, audit_document  # noqa: E402
from wuduh.model import ReadabilityModel  # noqa: E402

# One 21-word hard sentence (level ~16.2, no long-sentence flag at <=25 words).
SINGLE_HARD = (
    "تستدعي المعالجة المنهجية للظواهر الاجتماعية المعقدة استحضار الأطر النظرية "
    "المتعددة وتفكيك البنى المؤسسية المهيمنة وإعادة تشكيل منظومات الإنتاج "
    "المعرفي المعاصرة برمتها."
)
IDENTICAL_FILLER = "اشرب الماء."
VARIED_FILLERS = [
    "اشرب الماء", "كل الخبز", "نم جيدا", "امش قليلا", "اغسل يديك",
    "اجلس هنا", "افتح النافذة", "خذ وقتك", "ابتسم اليوم", "تنفس بعمق",
]


def verdict_0_1_0_rule(audit) -> str:
    """Simulate the 0.1.0 verdict from the audited sentence list."""
    target = audit.target_level
    mean = statistics.fmean(s.level for s in audit.sentences)
    pct_above = 100.0 * sum(1 for s in audit.sentences
                            if s.level > target) / len(audit.sentences)
    long_count = sum(1 for s in audit.sentences
                     if any(f.startswith("long_sentence") for f in s.flags))
    reasons = (pct_above > DEFAULT_POLICY["max_pct_above_target"]
               or mean > target + DEFAULT_POLICY["max_mean_level_over_target"]
               or long_count > 0)
    if not reasons:
        return "PASS"
    if pct_above > 2 * DEFAULT_POLICY["max_pct_above_target"] or mean > target + 3:
        return "FAIL"
    return "REVIEW"


def variant(model, name, text, policy=None):
    audit = audit_document(text, model, policy)
    return {
        "variant": name,
        "target_level": audit.target_level,
        "sentences": len(audit.sentences),
        "words": audit.word_count,
        "mean_level": round(audit.mean_level, 2),
        "word_weighted_mean_level": round(audit.word_weighted_mean_level, 2),
        "pct_sentences_above_target": round(audit.pct_above_target, 1),
        "pct_words_above_target": round(audit.pct_words_above_target, 1),
        "verdict_0_1_0_rule_simulation": verdict_0_1_0_rule(audit),
        "verdict_current": audit.verdict,
        "reasons_current": audit.reasons,
    }


def main() -> int:
    model = ReadabilityModel.load()
    with open(os.path.join(ROOT, "examples/patient-instructions-hard.txt"),
              encoding="utf-8") as fh:
        hard = fh.read()
    with open(os.path.join(ROOT, "examples/patient-instructions-plain.txt"),
              encoding="utf-8") as fh:
        plain = fh.read()

    rows = []
    for n in (0, 1, 3, 5, 10):
        text = SINGLE_HARD + " " + " ".join([IDENTICAL_FILLER] * n)
        rows.append(variant(model, f"single_hard+{n}_identical_fillers", text))
    for n in (0, 5, 10, 15, 20, 30):
        fillers = [VARIED_FILLERS[i % len(VARIED_FILLERS)] + "."
                   for i in range(n)]
        rows.append(variant(model, f"hard_example+{n}_varied_fillers",
                            hard + " " + " ".join(fillers)))
    rows.append(variant(model, "control_plain_target11", plain,
                        {"target_level": 11}))
    rows.append(variant(model, "control_plain_target9", plain))
    rows.append(variant(model, "control_hard_target9", hard))

    result = {
        "benchmark": "wuduh gate robustness: filler-gaming attack",
        "note": ("verdict_0_1_0_rule_simulation recomputes the 0.1.0 "
                 "sentence-count verdict from the same sentence list; "
                 "verdict_current is the actual audit (word-weighted)."),
        "single_hard_sentence": SINGLE_HARD,
        "identical_filler": IDENTICAL_FILLER,
        "varied_fillers": [f + "." for f in VARIED_FILLERS],
        "rows": rows,
    }
    out = os.path.join(ROOT, "docs/gate-robustness.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)

    print(f"{'variant':38} {'words':>5} {'mean':>6} {'ww-mean':>7} "
          f"{'sent%':>6} {'word%':>6}  {'0.1.0-rule':>10}  current")
    for r in rows:
        print(f"{r['variant']:38} {r['words']:>5} {r['mean_level']:>6.2f} "
              f"{r['word_weighted_mean_level']:>7.2f} "
              f"{r['pct_sentences_above_target']:>6.1f} "
              f"{r['pct_words_above_target']:>6.1f}  "
              f"{r['verdict_0_1_0_rule_simulation']:>10}  {r['verdict_current']}")
    print(f"\nwrote {os.path.relpath(out, ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
