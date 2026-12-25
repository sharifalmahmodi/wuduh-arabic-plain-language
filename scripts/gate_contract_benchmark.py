#!/usr/bin/env python3
"""Gate-contract benchmark: headings, policy validation, batch errors.

Deterministic and rerunnable (offline, stdlib only):

    python scripts/gate_contract_benchmark.py

Writes docs/gate-contract.json and prints compact tables. Three contract
gaps measured on 0.2.0 and fixed in 0.3.0:

1. Heading bypass: every '#' line was skipped regardless of length, so the
   hard example with each line prefixed '# ' plus one plain 4-word sentence
   PASSED with only 4 of 105 words graded. Since 0.3.0 a heading longer
   than 8 words is prose and is graded; short headings stay structure.
2. Policy contract: unknown/typo'd keys were silently ignored, NaN/inf/
   out-of-range targets accepted (NaN target passed any document), and
   bool/string values coerced or crashed inconsistently. Since 0.3.0 every
   invalid policy is refused by name (PolicyContractError).
3. Batch silent pass: an empty or nonexistent batch directory exited 0
   with no output. Since 0.3.0 batch errors exit 3 with a stderr message.

"legacy_0_2_0_simulation" columns recompute the old rules after the fix --
heading lines stripped before audit (the old skip rule), the old verdict
formulas and float()/int() coercions applied to the same sentence list,
and the old batch loop -- so this script still shows before/after on
0.3.0. They are labelled simulations, not runs of the old release; the
simulated outcomes were checked against live 0.2.0 probes before the fix.
"current" columns are the actual 0.3.0 audit / CLI.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from wuduh.audit import (  # noqa: E402
    DEFAULT_POLICY,
    PolicyContractError,
    audit_document,
)
from wuduh.model import ReadabilityModel  # noqa: E402
from wuduh.normalize import tokens  # noqa: E402

PLAIN_SENTENCE = "اشرب الماء كل يوم."  # 4 words

# (case name, invalid policy, name the refusal must mention)
POLICY_GRID = [
    ("typo_key", {"target_levl": 11}, "target_levl"),
    ("unknown_key", {"strict_mode": True}, "strict_mode"),
    ("target_nan", {"target_level": float("nan")}, "target_level"),
    ("target_inf", {"target_level": float("inf")}, "target_level"),
    ("target_neg_inf", {"target_level": float("-inf")}, "target_level"),
    ("target_0", {"target_level": 0}, "target_level"),
    ("target_20", {"target_level": 20}, "target_level"),
    ("target_99", {"target_level": 99}, "target_level"),
    ("target_-5", {"target_level": -5}, "target_level"),
    ("target_bool", {"target_level": True}, "target_level"),
    ("target_string", {"target_level": "9"}, "target_level"),
    ("target_none", {"target_level": None}, "target_level"),
    ("pct_above_-1", {"max_pct_above_target": -1}, "max_pct_above_target"),
    ("pct_above_101", {"max_pct_above_target": 101}, "max_pct_above_target"),
    ("pct_above_nan", {"max_pct_above_target": float("nan")},
     "max_pct_above_target"),
    ("pct_above_bool", {"max_pct_above_target": True},
     "max_pct_above_target"),
    ("pct_above_string", {"max_pct_above_target": "20"},
     "max_pct_above_target"),
    ("pct_words_-1", {"max_pct_words_above_target": -1},
     "max_pct_words_above_target"),
    ("pct_words_101", {"max_pct_words_above_target": 101},
     "max_pct_words_above_target"),
    ("pct_words_nan", {"max_pct_words_above_target": float("nan")},
     "max_pct_words_above_target"),
    ("max_sentence_words_0", {"max_sentence_words": 0},
     "max_sentence_words"),
    ("max_sentence_words_-1", {"max_sentence_words": -1},
     "max_sentence_words"),
    ("max_sentence_words_2.5", {"max_sentence_words": 2.5},
     "max_sentence_words"),
    ("max_sentence_words_bool", {"max_sentence_words": True},
     "max_sentence_words"),
    ("max_sentence_words_string", {"max_sentence_words": "25"},
     "max_sentence_words"),
    ("mean_over_negative", {"max_mean_level_over_target": -0.5},
     "max_mean_level_over_target"),
    ("mean_over_nan", {"max_mean_level_over_target": float("nan")},
     "max_mean_level_over_target"),
    ("mean_over_inf", {"max_mean_level_over_target": float("inf")},
     "max_mean_level_over_target"),
    ("non_dict_policy", ["target_level", 9], "policy"),
]


def read_example(name):
    with open(os.path.join(ROOT, "examples", name), encoding="utf-8") as fh:
        return fh.read()


def as_headings(text):
    """Prefix every non-empty line with '# ' (the heading-bypass transform)."""
    return "\n".join("# " + line for line in text.splitlines() if line.strip())


def audit_row(model, text, policy=None):
    doc_words = len(tokens(text))
    try:
        audit = audit_document(text, model, policy)
    except ValueError as exc:
        return {"outcome": f"error:{type(exc).__name__}: {exc}",
                "doc_words": doc_words, "graded_words": 0,
                "coverage_pct": 0.0, "sentences": 0}
    return {"outcome": audit.verdict, "doc_words": doc_words,
            "graded_words": audit.word_count,
            "coverage_pct": round(100.0 * audit.word_count / doc_words, 1)
            if doc_words else 0.0,
            "sentences": len(audit.sentences),
            "ungraded_heading_words": audit.ungraded_heading_words,
            "levels": [s.level for s in audit.sentences]}


def legacy_heading_row(model, text):
    """Simulate the 0.2.0 rule: skip every '#' line, grade the rest."""
    kept = "\n".join(line for line in text.splitlines()
                     if not line.strip().startswith("#"))
    row = audit_row(model, kept)
    row["doc_words"] = len(tokens(text))  # coverage is vs the full document
    row["coverage_pct"] = (round(100.0 * row["graded_words"]
                                 / row["doc_words"], 1)
                           if row["doc_words"] else 0.0)
    return row


def legacy_policy_outcome(policy, sentences):
    """Simulate the 0.2.0 verdict formulas/coercions on the same sentences.

    Mirrors the old audit_document arithmetic exactly, including the reason
    f-strings (whose ':g' formatting is what crashed a string percentage).
    Returns a verdict, or 'crash:<Type>: <message>'.
    """
    try:
        pol = {**DEFAULT_POLICY, **policy}
        target = float(pol["target_level"])
        max_sentence_words = int(pol["max_sentence_words"])
        levels = [s.level for s in sentences]
        pct_above = 100.0 * sum(1 for lv in levels if lv > target) / len(levels)
        total_words = sum(s.words for s in sentences)
        word_weighted_mean = (sum(s.level * s.words for s in sentences)
                              / total_words)
        pct_words_above = (100.0 * sum(s.words for s in sentences
                                       if s.level > target) / total_words)
        max_pct_words = float(pol.get(
            "max_pct_words_above_target",
            float(pol["max_pct_above_target"]) + 5.0))
        reasons = []
        if pct_above > float(pol["max_pct_above_target"]):
            reasons.append(
                f"{pct_above:.0f}% of sentences are above target level "
                f"{target:g} (policy allows {pol['max_pct_above_target']:g}%)")
        if pct_words_above > max_pct_words:
            reasons.append(
                f"{pct_words_above:.0f}% of words are in sentences above "
                f"target level {target:g} (policy allows "
                f"{max_pct_words:g}% of words)")
        if word_weighted_mean > target + float(
                pol["max_mean_level_over_target"]):
            reasons.append(
                f"word-weighted mean level {word_weighted_mean:.1f} exceeds "
                f"target {target:g} by more than "
                f"{pol['max_mean_level_over_target']:g}")
        long_count = sum(1 for s in sentences if s.words > max_sentence_words)
        if long_count:
            reasons.append(f"{long_count} sentence(s) longer than "
                           f"{pol['max_sentence_words']} words")
        if not reasons:
            return "PASS"
        if (pct_words_above > 2 * max_pct_words
                or word_weighted_mean > target + 3
                or pct_above > 2 * float(pol["max_pct_above_target"])):
            return "FAIL"
        return "REVIEW"
    except Exception as exc:  # noqa: BLE001 - recording legacy behaviour
        return f"crash:{type(exc).__name__}: {exc}"


def legacy_batch_exit(directory):
    """Simulate the 0.2.0 batch loop: worst verdict exit, 0 if none audited."""
    audited = [p for p in sorted(Path(directory).glob("*"))
               if p.suffix.lower() in {".txt", ".md"} and p.is_file()]
    return {"exit": 0, "audited_files": len(audited), "output": ""}


def current_batch(directory, tmp):
    env = {**os.environ,
           "PYTHONPATH": os.path.join(ROOT, "src")
           + os.pathsep + os.environ.get("PYTHONPATH", "")}
    proc = subprocess.run([sys.executable, "-m", "wuduh", "batch", directory],
                          capture_output=True, text=True, env=env)
    return {"exit": proc.returncode,
            "stdout": proc.stdout.strip().replace(tmp, "<tmp>"),
            "stderr": proc.stderr.strip().replace(tmp, "<tmp>")}


def main() -> int:
    model = ReadabilityModel.load()
    hard = read_example("patient-instructions-hard.txt")
    plain = read_example("patient-instructions-plain.txt")

    heading_variants = [
        ("hard_all_lines_as_headings", as_headings(hard)),
        ("plain_all_lines_as_headings", as_headings(plain)),
        ("hard_as_headings_plus_plain_sentence",
         as_headings(hard) + "\n" + PLAIN_SENTENCE),
    ]
    headings = [{
        "variant": name,
        "legacy_0_2_0_simulation": legacy_heading_row(model, text),
        "current": audit_row(model, text),
    } for name, text in heading_variants]

    plain_sentences = audit_document(plain, model).sentences
    grid = []
    for name, policy, expected_name in POLICY_GRID:
        legacy = legacy_policy_outcome(policy, plain_sentences)
        try:
            current = audit_document(plain, model, policy).verdict
            refused, message = False, ""
        except PolicyContractError as exc:
            current, refused, message = "refused", True, str(exc)
        grid.append({
            "case": name, "policy_repr": repr(policy),
            "legacy_0_2_0_simulation": legacy,
            "legacy_silently_accepted": legacy in ("PASS", "REVIEW", "FAIL"),
            "current": current, "refused": refused,
            "refusal_names_key": refused and expected_name in message,
            "refusal_message": message,
        })
    policy_summary = {
        "total": len(grid),
        "legacy_silently_accepted": sum(
            g["legacy_silently_accepted"] for g in grid),
        "legacy_crashed": sum(not g["legacy_silently_accepted"]
                              for g in grid),
        "current_refused": sum(g["refused"] for g in grid),
        "current_refused_by_name": sum(g["refusal_names_key"] for g in grid),
    }

    batch = []
    with tempfile.TemporaryDirectory() as tmp:
        empty = os.path.join(tmp, "empty"); os.mkdir(empty)
        notxt = os.path.join(tmp, "notxt"); os.mkdir(notxt)
        with open(os.path.join(notxt, "notes.rst"), "w",
                  encoding="utf-8") as fh:
            fh.write("hello\n")
        for name, path in [("empty_dir", empty),
                           ("missing_dir", os.path.join(tmp, "nope")),
                           ("no_txt_md_dir", notxt)]:
            batch.append({
                "case": name,
                "legacy_0_2_0_simulation": legacy_batch_exit(path),
                "current": current_batch(path, tmp),
            })

    controls = [
        {"variant": "control_plain_target11",
         **audit_row(model, plain, {"target_level": 11})},
        {"variant": "control_plain_target9", **audit_row(model, plain)},
        {"variant": "control_hard_target9", **audit_row(model, hard)},
    ]

    attack = next(h for h in headings
                  if h["variant"] == "hard_as_headings_plus_plain_sentence")
    bars = {
        "heading_attack_not_pass": attack["current"]["outcome"] != "PASS",
        "heading_attack_coverage_gte_90pct":
            attack["current"]["coverage_pct"] >= 90.0,
        "invalid_policies_all_refused_by_name":
            policy_summary["current_refused_by_name"] == len(grid),
        "batch_empty_and_missing_exit_nonzero": all(
            b["current"]["exit"] != 0 for b in batch
            if b["case"] in ("empty_dir", "missing_dir")),
        "controls_unchanged": [c["outcome"] for c in controls]
        == ["PASS", "REVIEW", "FAIL"],
    }

    result = {
        "benchmark": "wuduh gate contract: headings / policy / batch",
        "note": ("legacy_0_2_0_simulation columns recompute the 0.2.0 rules "
                 "(heading lines stripped before audit; old verdict "
                 "formulas and float()/int() coercions on the same "
                 "sentences; old batch loop). They are simulations, not "
                 "runs of the old release. current columns are the actual "
                 "audit/CLI of this version."),
        "plain_sentence_appended": PLAIN_SENTENCE,
        "headings": headings,
        "policy_grid": grid,
        "policy_summary": policy_summary,
        "batch": batch,
        "controls": controls,
        "bars": bars,
    }
    out = os.path.join(ROOT, "docs/gate-contract.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)

    print("Headings (graded-word coverage vs full document):")
    print(f"{'variant':42} {'legacy':>28} {'current':>28}")
    for h in headings:
        leg, cur = h["legacy_0_2_0_simulation"], h["current"]
        print(f"{h['variant']:42} "
              f"{leg['outcome'][:12]:>12} {leg['graded_words']:>3}/"
              f"{leg['doc_words']:<3} {leg['coverage_pct']:>5.1f}%  "
              f"{cur['outcome'][:12]:>12} {cur['graded_words']:>3}/"
              f"{cur['doc_words']:<3} {cur['coverage_pct']:>5.1f}%")
    print(f"\nInvalid policies ({policy_summary['total']} cases, plain doc): "
          f"legacy silently accepted "
          f"{policy_summary['legacy_silently_accepted']}, crashed "
          f"{policy_summary['legacy_crashed']}; current refused "
          f"{policy_summary['current_refused']} "
          f"({policy_summary['current_refused_by_name']} by name)")
    for g in grid:
        print(f"  {g['case']:28} legacy={g['legacy_0_2_0_simulation'][:44]:44} "
              f"current={g['current']}")
    print("\nBatch:")
    for b in batch:
        print(f"  {b['case']:14} legacy exit="
              f"{b['legacy_0_2_0_simulation']['exit']} (silent)  "
              f"current exit={b['current']['exit']}  "
              f"{b['current']['stderr']}")
    print("\nControls: " + ", ".join(
        f"{c['variant']}={c['outcome']}" for c in controls))
    print("Bars: " + ", ".join(f"{k}={v}" for k, v in bars.items()))
    print(f"\nwrote {os.path.relpath(out, ROOT)}")
    return 0 if all(bars.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
