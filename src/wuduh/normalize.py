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
_HEADING = re.compile(r"^(?:#+\s*)+")

# A heading of at most this many words is structure (a section label) and is
# not graded. Longer "headings" are prose wearing a '#': before 0.3.0 every
# '#' line was skipped regardless of length, so prefixing a hard document's
# lines with '# ' hid it from the gate entirely (measured: hard example as
# headings + one plain 4-word sentence passed with 4 of 105 words graded).
# 8 words is generous for a real label -- the example headings are 4 and 6
# words -- while any sentence-length heading text is now graded as prose.
MAX_UNGRADED_HEADING_WORDS = 8


def normalize(text: str) -> str:
    """Fold orthographic variants so spelling variants share features."""
    text = _BIDI.sub("", text)
    text = _DIACRITICS.sub("", text).replace(_TATWEEL, "")
    return text.translate(_FOLD)


def tokens(text: str) -> list[str]:
    return _WORD.findall(normalize(text))


def arabic_tokens(text: str) -> list[str]:
    return [t for t in tokens(text) if any("؀" <= c <= "ۿ" for c in t)]


def _heading_text(block: str) -> str | None:
    """Heading text of a stripped line, or None if it is not a heading."""
    if not block.startswith("#"):
        return None
    return _HEADING.sub("", block).strip()


def split_sentences(text: str) -> list[str]:
    """Split a document into sentences; short headings are not graded.

    A heading longer than MAX_UNGRADED_HEADING_WORDS words is prose: its
    '#' markers are stripped and it is split into sentences like any other
    line, so hard text cannot be hidden from the gate behind '# ' prefixes.
    """
    sentences: list[str] = []
    for block in re.split(r"\n", text):
        block = block.strip(" \t-•*")
        if not block:
            continue
        heading = _heading_text(block)
        if heading is not None:
            if len(tokens(heading)) <= MAX_UNGRADED_HEADING_WORDS:
                continue  # short heading: structure, not prose to grade
            block = heading  # long heading: grade it as prose
        if len(block.split()) <= 3:
            sentences.append(block)
            continue
        for part in _SENT_SPLIT.split(block):
            part = part.strip()
            if part:
                sentences.append(part)
    return [s for s in sentences if tokens(s)]


def ungraded_heading_words(text: str) -> int:
    """Words sitting in short (ungraded) headings.

    Residual bound of the heading rule: prose chopped into many headings of
    <= MAX_UNGRADED_HEADING_WORDS words each is still ungraded in aggregate.
    The audit surfaces this count and flags documents where it exceeds the
    graded word count, rather than pretending the bound does not exist.
    """
    total = 0
    for block in re.split(r"\n", text):
        heading = _heading_text(block.strip(" \t-•*"))
        if heading is not None:
            words = len(tokens(heading))
            if words <= MAX_UNGRADED_HEADING_WORDS:
                total += words
    return total


def arabic_share(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for c in letters if "؀" <= c <= "ۿ") / len(letters)
