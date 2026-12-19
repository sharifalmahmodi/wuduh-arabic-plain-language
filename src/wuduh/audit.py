"""Document-level plain-language audit and release gate."""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field

from .model import ReadabilityModel, band
from .normalize import arabic_share, split_sentences, tokens

DEFAULT_POLICY = {
    "target_level": 9,          # middle-school band on the 1-19 BAREC scale
    "max_pct_above_target": 20.0,
    "max_sentence_words": 25,
    "max_mean_level_over_target": 1.0,
}

# Imperative / next-step cues common in Arabic public instructions.
_ACTION_CUES = [
    "اتصل", "راجع", "اذهب", "خذ", "تناول", "اشرب", "تجنب", "احضر", "سجل",
    "املأ", "قدم", "زر", "توقف", "اتبع", "احرص", "تأكد", "اسأل", "اطلب",
    "call", "visit", "take", "bring", "avoid", "contact",
]
_CONTACT = re.compile(r"(\+?\d[\d\s-]{6,}\d|[\w.]+@[\w.]+\.\w+|https?://)")


@dataclass
class SentenceAudit:
    text: str
    level: float
    low: float
    high: float
    band: str
    words: int
    flags: list[str] = field(default_factory=list)
    hard_words: list[dict] = field(default_factory=list)
    uncertain: bool = False


@dataclass
class DocumentAudit:
    verdict: str  # PASS | REVIEW | FAIL
    target_level: float
    sentences: list[SentenceAudit]
    mean_level: float
    median_level: float
    p90_level: float
    pct_above_target: float
    word_count: int
    arabic_share: float
    actionability: dict
    reasons: list[str]
    distribution: dict

    def to_dict(self) -> dict:
        return {
            "verdict": self.verdict,
            "target_level": self.target_level,
            "target_band": band(self.target_level),
            "mean_level": round(self.mean_level, 2),
            "median_level": round(self.median_level, 2),
            "p90_level": round(self.p90_level, 2),
            "pct_sentences_above_target": round(self.pct_above_target, 1),
            "word_count": self.word_count,
            "sentence_count": len(self.sentences),
            "arabic_share": round(self.arabic_share, 3),
            "distribution_by_band": self.distribution,
            "actionability": self.actionability,
            "reasons": self.reasons,
            "hardest_sentences": [
                {"text": s.text, "level": s.level, "flags": s.flags,
                 "hard_words": s.hard_words}
                for s in sorted(self.sentences, key=lambda s: -s.level)[:5]
            ],
            "sentences": [
                {"text": s.text, "level": s.level, "interval": [s.low, s.high],
                 "band": s.band, "words": s.words, "flags": s.flags,
                 "hard_words": s.hard_words, "uncertain": s.uncertain}
                for s in self.sentences
            ],
        }


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, int(round(pct / 100 * (len(ordered) - 1))))
    return ordered[idx]


def audit_document(text: str, model: ReadabilityModel,
                   policy: dict | None = None) -> DocumentAudit:
    pol = {**DEFAULT_POLICY, **(policy or {})}
    target = float(pol["target_level"])
    sentences: list[SentenceAudit] = []
    for sent in split_sentences(text):
        pred = model.predict(sent)
        words = len(tokens(sent))
        flags: list[str] = []
        if words > int(pol["max_sentence_words"]):
            flags.append(f"long_sentence:{words}_words")
        if pred.level > target:
            flags.append("above_target")
        if pred.uncertain:
            flags.append("uncertain_prediction")
        if re.search(r"\d", sent) and not re.search(
                r"(مل|مجم|جرام|يوم|أيام|ساعة|دقيقة|مرة|مرات|ريال|دينار|%|٪)", sent):
            flags.append("number_without_unit_or_time")
        sentences.append(SentenceAudit(
            text=sent, level=pred.level, low=pred.low, high=pred.high,
            band=band(pred.level), words=words, flags=flags,
            hard_words=model.hard_words(sent, target),
            uncertain=pred.uncertain,
        ))
    if not sentences:
        raise ValueError("no sentences found in document")
    levels = [s.level for s in sentences]
    mean = statistics.fmean(levels)
    pct_above = 100.0 * sum(1 for lv in levels if lv > target) / len(levels)
    distribution: dict[str, int] = {}
    for s in sentences:
        distribution[s.band] = distribution.get(s.band, 0) + 1
    lowered = text.lower()
    actionability = {
        "has_headings": bool(re.search(r"^#{1,3}\s", text, re.M)),
        "has_lists": bool(re.search(r"^\s*[-•*]\s|^\s*\d+[.)]\s", text, re.M)),
        "action_cues": sum(lowered.count(c) for c in _ACTION_CUES),
        "has_contact_or_link": bool(_CONTACT.search(text)),
    }
    reasons: list[str] = []
    if pct_above > float(pol["max_pct_above_target"]):
        reasons.append(
            f"{pct_above:.0f}% of sentences are above target level {target:g} "
            f"(policy allows {pol['max_pct_above_target']:g}%)")
    if mean > target + float(pol["max_mean_level_over_target"]):
        reasons.append(f"mean level {mean:.1f} exceeds target {target:g} by more than "
                       f"{pol['max_mean_level_over_target']:g}")
    long_count = sum(1 for s in sentences if any(f.startswith("long_sentence") for f in s.flags))
    if long_count:
        reasons.append(f"{long_count} sentence(s) longer than {pol['max_sentence_words']} words")
    if not reasons:
        verdict = "PASS"
    elif pct_above > 2 * float(pol["max_pct_above_target"]) or mean > target + 3:
        verdict = "FAIL"
    else:
        verdict = "REVIEW"
    return DocumentAudit(
        verdict=verdict, target_level=target, sentences=sentences,
        mean_level=mean, median_level=statistics.median(levels),
        p90_level=_percentile(levels, 90), pct_above_target=pct_above,
        word_count=sum(s.words for s in sentences),
        arabic_share=arabic_share(text), actionability=actionability,
        reasons=reasons, distribution=distribution,
    )


def compare_documents(before: str, after: str, model: ReadabilityModel,
                      policy: dict | None = None) -> dict:
    a = audit_document(before, model, policy)
    b = audit_document(after, model, policy)
    return {
        "before": {"verdict": a.verdict, "mean_level": round(a.mean_level, 2),
                   "pct_above_target": round(a.pct_above_target, 1),
                   "sentences": len(a.sentences), "words": a.word_count},
        "after": {"verdict": b.verdict, "mean_level": round(b.mean_level, 2),
                  "pct_above_target": round(b.pct_above_target, 1),
                  "sentences": len(b.sentences), "words": b.word_count},
        "delta_mean_level": round(b.mean_level - a.mean_level, 2),
        "delta_pct_above_target": round(b.pct_above_target - a.pct_above_target, 1),
        "improved": b.mean_level < a.mean_level and b.pct_above_target <= a.pct_above_target,
    }
