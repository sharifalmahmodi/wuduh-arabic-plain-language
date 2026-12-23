"""Wuduh command line: audit | compare | batch | model-info."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .audit import audit_document, compare_documents
from .model import ReadabilityModel
from .report import render_html

EXIT = {"PASS": 0, "REVIEW": 1, "FAIL": 2}


def _read(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def _policy(args) -> dict:
    policy = {}
    if getattr(args, "policy", None):
        policy.update(json.loads(Path(args.policy).read_text(encoding="utf-8")))
    if getattr(args, "target", None) is not None:
        policy["target_level"] = args.target
    return policy


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="wuduh",
        description="Offline Arabic plain-language release gate (BAREC levels 1-19).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_audit = sub.add_parser("audit", help="audit one document")
    p_audit.add_argument("file", help="UTF-8 text/Markdown file, or - for stdin")
    p_audit.add_argument("--target", type=float, default=None,
                         help="target readability level 1-19 (default 9)")
    p_audit.add_argument("--policy", help="JSON policy file")
    p_audit.add_argument("--json", dest="json_out", help="write JSON report here")
    p_audit.add_argument("--html", dest="html_out", help="write RTL HTML report here")

    p_cmp = sub.add_parser("compare", help="compare a revision against the original")
    p_cmp.add_argument("before"); p_cmp.add_argument("after")
    p_cmp.add_argument("--target", type=float, default=None)
    p_cmp.add_argument("--policy")

    p_batch = sub.add_parser("batch", help="audit every .txt/.md file in a directory")
    p_batch.add_argument("directory")
    p_batch.add_argument("--target", type=float, default=None)
    p_batch.add_argument("--policy")
    p_batch.add_argument("--json", dest="json_out")

    sub.add_parser("model-info", help="print training data and measured metrics")
    args = parser.parse_args(argv)
    model = ReadabilityModel.load()

    if args.command == "model-info":
        print(json.dumps(model.meta, ensure_ascii=False, indent=2))
        return 0

    if args.command == "compare":
        result = compare_documents(_read(args.before), _read(args.after),
                                   model, _policy(args))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result["improved"] else 1

    if args.command == "batch":
        results, worst = [], 0
        for path in sorted(Path(args.directory).glob("*")):
            if path.suffix.lower() not in {".txt", ".md"} or not path.is_file():
                continue
            audit = audit_document(path.read_text(encoding="utf-8"), model, _policy(args))
            worst = max(worst, EXIT[audit.verdict])
            results.append({"file": path.name, "verdict": audit.verdict,
                            "mean_level": round(audit.mean_level, 2),
                            "word_weighted_mean_level":
                                round(audit.word_weighted_mean_level, 2),
                            "pct_above_target": round(audit.pct_above_target, 1),
                            "pct_words_above_target":
                                round(audit.pct_words_above_target, 1)})
            print(f"{audit.verdict:6} mean={audit.mean_level:5.1f} "
                  f"above={audit.pct_above_target:4.0f}% "
                  f"words-above={audit.pct_words_above_target:4.0f}%  {path.name}")
        if args.json_out:
            Path(args.json_out).write_text(
                json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        return worst

    audit = audit_document(_read(args.file), model, _policy(args))
    print(f"Wuduh verdict: {audit.verdict}  "
          f"mean level {audit.mean_level:.1f}/19  "
          f"word-weighted {audit.word_weighted_mean_level:.1f}/19  "
          f"target {audit.target_level:g}  "
          f"{audit.pct_above_target:.0f}% of {len(audit.sentences)} sentences above target, "
          f"{audit.pct_words_above_target:.0f}% of words above target")
    for reason in audit.reasons:
        print(f"  - {reason}")
    print("Hardest sentences:")
    for s in sorted(audit.sentences, key=lambda s: -s.level)[:3]:
        print(f"  [{s.level:.1f}] {s.text}")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(audit.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    if args.html_out:
        Path(args.html_out).write_text(render_html(audit), encoding="utf-8")
    return EXIT[audit.verdict]


if __name__ == "__main__":
    raise SystemExit(main())
