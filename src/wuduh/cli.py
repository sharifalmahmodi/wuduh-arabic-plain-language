"""Wuduh command line: audit | compare | batch | model-info.

Exit codes: 0 PASS, 1 REVIEW, 2 FAIL, 3 error (bad policy, unreadable or
empty document, batch directory missing/empty, per-file batch errors).
Before 0.3.0 an empty or missing batch directory exited 0 silently and a
malformed policy was ignored or crashed with a traceback, so CI could go
green having audited nothing; exit 3 makes "audited nothing / bad input"
distinguishable from every verdict.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .audit import (
    PolicyContractError,
    audit_document,
    compare_documents,
    validate_policy,
)
from .model import ReadabilityModel
from .report import render_html

EXIT = {"PASS": 0, "REVIEW": 1, "FAIL": 2}
EXIT_ERROR = 3


def _read(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def _policy(args) -> dict:
    policy = {}
    if getattr(args, "policy", None):
        raw = Path(args.policy).read_text(encoding="utf-8")
        try:
            loaded = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise PolicyContractError(
                f"policy file {args.policy}: invalid JSON: {exc}") from exc
        if not isinstance(loaded, dict):
            raise PolicyContractError(
                f"policy file {args.policy}: policy must be a JSON object "
                f"of policy keys, got {loaded!r} "
                f"({type(loaded).__name__})")
        policy.update(loaded)
    if getattr(args, "target", None) is not None:
        policy["target_level"] = args.target
    validate_policy(policy)  # refuse by name before doing any work
    return policy


def _batch(args, model: ReadabilityModel) -> int:
    directory = Path(args.directory)
    if not directory.is_dir():
        print(f"wuduh: error: batch directory does not exist or is not "
              f"a directory: {args.directory}", file=sys.stderr)
        return EXIT_ERROR
    paths = [p for p in sorted(directory.glob("*"))
             if p.suffix.lower() in {".txt", ".md"} and p.is_file()]
    if not paths:
        print(f"wuduh: error: no auditable .txt/.md files in "
              f"{args.directory}", file=sys.stderr)
        return EXIT_ERROR
    policy = _policy(args)
    results, worst, errors = [], 0, 0
    for path in paths:
        try:
            audit = audit_document(path.read_text(encoding="utf-8"),
                                   model, policy)
        except (ValueError, OSError) as exc:
            # Per-file error: report it, keep auditing the rest, and let
            # error exit 3 dominate any verdict exit overall.
            errors += 1
            print(f"ERROR  {path.name}: {exc}", file=sys.stderr)
            results.append({"file": path.name, "error": str(exc)})
            continue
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
            json.dumps(results, ensure_ascii=False, indent=2),
            encoding="utf-8")
    return EXIT_ERROR if errors else worst


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="wuduh",
        description="Offline Arabic plain-language release gate (BAREC levels 1-19). "
                    "Exit codes: 0 PASS, 1 REVIEW, 2 FAIL, 3 error.")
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

    try:
        if args.command == "model-info":
            print(json.dumps(model.meta, ensure_ascii=False, indent=2))
            return 0

        if args.command == "compare":
            result = compare_documents(_read(args.before), _read(args.after),
                                       model, _policy(args))
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result["improved"] else 1

        if args.command == "batch":
            return _batch(args, model)

        audit = audit_document(_read(args.file), model, _policy(args))
    except (ValueError, OSError) as exc:
        # PolicyContractError, empty/no-sentence document, unreadable file:
        # a clear message and exit 3, never a traceback or a silent PASS.
        print(f"wuduh: error: {exc}", file=sys.stderr)
        return EXIT_ERROR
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
    try:
        if args.json_out:
            Path(args.json_out).write_text(
                json.dumps(audit.to_dict(), ensure_ascii=False, indent=2),
                encoding="utf-8")
        if args.html_out:
            Path(args.html_out).write_text(render_html(audit),
                                           encoding="utf-8")
    except OSError as exc:
        print(f"wuduh: error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    return EXIT[audit.verdict]


if __name__ == "__main__":
    raise SystemExit(main())
