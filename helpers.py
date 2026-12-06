"""Small pure helpers: word ranges, word count and the input fingerprint."""

import hashlib

from models import WORD_RANGES, Length


def range_text(length) -> str:
    """The word range as shown to the user and the model, e.g. "150–400"."""
    lo, hi = WORD_RANGES[length]
    if lo == 0:
        return f"under {hi}"
    return f"{lo}–{hi}"


def word_count(summary) -> int:
    """Count the words in the section headings and bullets (not the title)."""
    parts = []
    for section in summary.sections:
        parts.append(section.heading)
        parts.extend(section.bullets)
    return len(" ".join(parts).split())


def within_word_range(count, length) -> bool:
    """True when count is inside the length's range widened by 10 %, inclusive."""
    lo, hi = WORD_RANGES[length]
    return lo * 9 // 10 <= count <= hi * 11 // 10


def input_fingerprint(source, raw, length, language, demo) -> str:
    """SHA-256 hex over the active tab's raw value plus the settings.

    In demo mode only "demo" is hashed, so editing the input does not mark
    demo results stale.
    """
    if demo:
        return hashlib.sha256(b"demo").hexdigest()
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    prefix = f"{source.value}|{length.value}|{language.value}|0|".encode("utf-8")
    return hashlib.sha256(prefix + raw).hexdigest()
