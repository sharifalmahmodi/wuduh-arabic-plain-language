"""Arabic text normalization and sentence segmentation (stdlib only)."""
from __future__ import annotations

import re

_DIACRITICS = re.compile(r"[ً-ٰٟ]")
_TATWEEL = "ـ"
_FOLD = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي",
    "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
    "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
    "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4",
    "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9",
})
_WORD = re.compile(r"[ء-يٮ-ۓ]+|[A-Za-z]+|\d+(?:[.,]\d+)?")
_SENT_SPLIT = re.compile(r"(?<=[.!؟?؛…])\s+|\n{2,}|\r\n{2,}")
_BIDI = re.compile(r"[‪-‮⁦-⁩‎‏]")


def normalize(text: str) -> str:
    """Fold orthographic variants so spelling variants share features."""
    text = _BIDI.sub("", text)
    text = _DIACRITICS.sub("", text).replace(_TATWEEL, "")
    return text.translate(_FOLD)


def tokens(text: str) -> list[str]:
    return _WORD.findall(normalize(text))


def arabic_tokens(text: str) -> list[str]:
    return [t for t in tokens(text) if any("؀" <= c <= "ۿ" for c in t)]


def split_sentences(text: str) -> list[str]:
    """Split a document into sentences; headings/list lines stay intact."""
    sentences: list[str] = []
    for block in re.split(r"\n", text):
        block = block.strip(" \t-•*")
        if not block:
            continue
        # Markdown headings and short list items are their own unit.
        if block.startswith("#"):
            continue  # headings are structure, not prose to grade
        if len(block.split()) <= 3:
            sentences.append(block)
            continue
        for part in _SENT_SPLIT.split(block):
            part = part.strip()
            if part:
                sentences.append(part)
    return [s for s in sentences if tokens(s)]


def arabic_share(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for c in letters if "؀" <= c <= "ۿ") / len(letters)
