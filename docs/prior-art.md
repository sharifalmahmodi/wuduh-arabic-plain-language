# Prior art and the gap Wuduh fills (searched 2026-12-20)

Searched: Arabic readability tools, SAMER, BAREC demo/shared task, Arabic PII
redactors, citation verifiers, slopsquatting detectors, AI-BOM tools, RAG
injection scanners, dataset linters, MCP scanners, Arabic tokenizer-tax tools,
agent trace/cost linters, Arabic crisis classification (Kawarith), Arabic
prompt compression. Most adjacent ideas already had multiple shipped tools in
2026 and were rejected for this project.

Closest prior art for readability:
- **BAREC demo** (CAMeL Lab): web system for sentence-level readability
  assessment and corpus search. Not an offline document gate.
- **SAMER Google Docs add-on**: word-level readability coloring to assist
  fiction simplification; corpus license is research-only/no-redistribution.
- **BAREC shared-task models** (e.g. MorphoArabia): sentence regressors,
  transformer-based, no document policy/verdict workflow.
- English plain-language checkers (Hemingway-style formulas) do not model
  Arabic morphology and are not trained on Arabic annotations.

Gap claimed (within the searched sources only): no tool found combining an
offline, zero-dependency Arabic document audit with a target-level policy gate
and CI exit codes, per-sentence distribution and hardest sentences, a learned
hard-word table, actionability checks, calibrated prediction intervals with
uncertainty flags, before/after revision comparison, and an RTL HTML report.
No first/only-in-the-world claim is made.
